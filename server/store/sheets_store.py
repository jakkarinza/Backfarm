"""Google Sheets-backed DataStore.

Design notes (read this before touching the write paths):

- TaskLog and AuditLog are APPEND-ONLY. Two workers toggling tasks at the same
  moment each get their own new row via `values.append` — the Sheets API
  serializes appends server-side, so neither write is lost. "Current done
  state" is derived by replaying the log (last action per key wins), never
  by mutating a cell. This is what avoids the lost-update bug described to
  the user (two phones saving over each other).

- Plots / Workers / Users / Assignments ARE mutated in place (a cell update),
  because they're edited rarely and by one person (the owner) almost always.
  Each row carries an `updatedAt` ISO timestamp used as an optimistic lock:
  read row -> remember its updatedAt -> write -> if a concurrent writer
  changed updatedAt first, raise ConflictError and the caller (api layer)
  retries the whole read-modify-write a few times.

- Reads are cached in-process for SHEETS_CACHE_TTL_SECONDS to stay under
  Sheets' per-minute quota when several phones poll at once. Writes
  invalidate that tab's cache entry immediately so the writer sees its own
  change on the next read.

This file is written to the same DataStore interface as MockStore and
exercised by the same test suite (tests/test_store_contract.py) but cannot
be hit by a live Google Sheet in this environment — there's no service
account credential available here. Wire up real credentials per
docs/GOOGLE_SHEETS_SETUP.md, then re-run the contract tests with
STORE_BACKEND=sheets pointed at a scratch spreadsheet before trusting it
with real farm data.
"""

import json
import string
import threading
import time
import uuid

from google.oauth2 import service_account
from googleapiclient.discovery import build

from ..auth import hash_pin
from .base import DataStore, ConflictError
from .mock_store import SEED_PLOTS, SEED_WORKERS, SEED_ASSIGNMENTS
from .. import config
from .utils import now_iso, local_today, ts_to_local_date

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

# tab name -> (header row, id column name used for row lookup)
SCHEMAS = {
    'Plots': (['id', 'name', 'variety', 'trees', 'area', 'health', 'lastVisit', 'taskIds', 'updatedAt'], 'id'),
    'Workers': (['id', 'name', 'role', 'avatar', 'color', 'avatarImg', 'updatedAt'], 'id'),
    'Users': (['id', 'name', 'role', 'workerId', 'pinHash', 'mustChangePin', 'updatedAt'], 'id'),
    'Assignments': (['key', 'workerIds', 'updatedAt'], 'key'),
    'TaskLog': (['id', 'ts', 'key', 'plotId', 'workerIds', 'actorId', 'action', 'pointsDelta', 'photoUrl'], None),
    'AuditLog': (['id', 'ts', 'actorId', 'actorName', 'action', 'target', 'before', 'after'], None),
    'TaskDefs': (['id', 'icon', 'label', 'bg', 'updatedAt'], 'id'),
    'LocalData': (['key', 'value', 'updatedAt'], 'key'),
}


class SheetsStore(DataStore):
    def __init__(self):
        if config.GOOGLE_CREDENTIALS_JSON:
            info = json.loads(config.GOOGLE_CREDENTIALS_JSON)
            creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        else:
            creds = service_account.Credentials.from_service_account_file(
                config.GOOGLE_CREDENTIALS_PATH, scopes=SCOPES,
            )
        self._svc = build('sheets', 'v4', credentials=creds, cache_discovery=False)
        self._sheet_id = config.GOOGLE_SHEET_ID
        self._lock = threading.RLock()
        self._cache: dict[str, tuple[float, list[list[str]]]] = {}
        self._tab_ids: dict[str, int] = {}
        self._ensure_tabs_exist()
        self._seed_if_empty()

    # ---- low-level sheet access -------------------------------------------------

    def _values(self):
        return self._svc.spreadsheets().values()

    def _existing_tab_titles(self):
        meta = self._svc.spreadsheets().get(spreadsheetId=self._sheet_id).execute()
        sheets = meta.get('sheets', [])
        self._tab_ids = {s['properties']['title']: s['properties']['sheetId'] for s in sheets}
        return set(self._tab_ids)

    def _ensure_tabs_exist(self):
        existing = self._existing_tab_titles()
        missing = [name for name in SCHEMAS if name not in existing]
        if missing:
            self._svc.spreadsheets().batchUpdate(
                spreadsheetId=self._sheet_id,
                body={'requests': [{'addSheet': {'properties': {'title': name}}} for name in missing]},
            ).execute()
            for name in missing:
                header, _ = SCHEMAS[name]
                self._values().update(
                    spreadsheetId=self._sheet_id, range=f'{name}!A1',
                    valueInputOption='RAW', body={'values': [header]},
                ).execute()

    def _seed_if_empty(self):
        if self._get_rows('Plots'):
            return
        for p in SEED_PLOTS:
            self._append_row('Plots', self._dict_to_row('Plots', {**p, 'taskIds': ','.join(p['taskIds']), 'updatedAt': now_iso()}))
        for w in SEED_WORKERS:
            self._append_row('Workers', self._dict_to_row('Workers', {**w, 'avatarImg': '', 'updatedAt': now_iso()}))
        self._append_row('Users', self._dict_to_row('Users', {
            'id': 'owner', 'name': 'เจ้าของสวน', 'role': 'owner', 'workerId': '',
            'pinHash': hash_pin(config.DEFAULT_OWNER_PIN), 'mustChangePin': 'true', 'updatedAt': now_iso(),
        }))
        for w in SEED_WORKERS:
            self._append_row('Users', self._dict_to_row('Users', {
                'id': w['id'], 'name': w['name'], 'role': 'worker', 'workerId': w['id'],
                'pinHash': hash_pin(config.DEFAULT_WORKER_PIN), 'mustChangePin': 'true', 'updatedAt': now_iso(),
            }))
        for key, worker_ids in SEED_ASSIGNMENTS.items():
            self._append_row('Assignments', self._dict_to_row('Assignments', {'key': key, 'workerIds': ','.join(worker_ids), 'updatedAt': now_iso()}))

    def _get_rows(self, tab) -> list[list[str]]:
        cached = self._cache.get(tab)
        now = time.monotonic()
        if cached and now - cached[0] < config.SHEETS_CACHE_TTL_SECONDS:
            return cached[1]
        header, _ = SCHEMAS[tab]
        last_col = chr(ord('A') + len(header) - 1)
        resp = self._values().get(spreadsheetId=self._sheet_id, range=f'{tab}!A2:{last_col}100000').execute()
        rows = resp.get('values', [])
        self._cache[tab] = (now, rows)
        return rows

    def _invalidate(self, tab):
        self._cache.pop(tab, None)

    def _dict_to_row(self, tab, d) -> list[str]:
        header, _ = SCHEMAS[tab]
        return [str(d.get(col, '')) for col in header]

    def _row_to_dict(self, tab, row) -> dict:
        header, _ = SCHEMAS[tab]
        padded = row + [''] * (len(header) - len(row))
        return dict(zip(header, padded))

    def _find_row(self, tab, id_value):
        """Returns (sheet_row_number_1_based_with_header, dict) or (None, None)."""
        header, id_col = SCHEMAS[tab]
        id_idx = header.index(id_col)
        for offset, row in enumerate(self._get_rows(tab)):
            padded = row + [''] * (len(header) - len(row))
            if padded[id_idx] == id_value:
                return offset + 2, self._row_to_dict(tab, row)  # +2: 1-based + header row
        return None, None

    def _append_row(self, tab, row_values):
        self._values().append(
            spreadsheetId=self._sheet_id, range=f'{tab}!A1',
            valueInputOption='RAW', insertDataOption='INSERT_ROWS',
            body={'values': [row_values]},
        ).execute()
        self._invalidate(tab)

    def _delete_row(self, tab, row_num):
        """row_num is the 1-based sheet row number (as returned by _find_row),
        i.e. already accounts for the header row."""
        if tab not in self._tab_ids:
            self._existing_tab_titles()
        self._svc.spreadsheets().batchUpdate(
            spreadsheetId=self._sheet_id,
            body={'requests': [{'deleteDimension': {'range': {
                'sheetId': self._tab_ids[tab], 'dimension': 'ROWS',
                'startIndex': row_num - 1, 'endIndex': row_num,
            }}}]},
        ).execute()
        self._invalidate(tab)

    def _write_row_with_lock(self, tab, id_value, mutate_fn, retries=None):
        """Read-modify-write a single row with optimistic locking.

        mutate_fn(current_dict) -> new_dict. Raises ConflictError if another
        writer updated the row between our read and write, after exhausting
        retries.
        """
        retries = config.SHEETS_WRITE_RETRY if retries is None else retries
        header, _ = SCHEMAS[tab]
        last_col = chr(ord('A') + len(header) - 1)
        for attempt in range(retries):
            self._invalidate(tab)
            row_num, current = self._find_row(tab, id_value)
            if row_num is None:
                raise KeyError(id_value)
            seen_updated_at = current.get('updatedAt')
            new_dict = mutate_fn(dict(current))
            new_dict['updatedAt'] = now_iso()
            # re-check nothing changed between our read and now, right before writing
            self._invalidate(tab)
            _, latest = self._find_row(tab, id_value)
            if latest.get('updatedAt') != seen_updated_at:
                if attempt == retries - 1:
                    raise ConflictError(f'{tab}:{id_value} changed concurrently after {retries} attempts')
                time.sleep(0.05 * (attempt + 1))
                continue
            self._values().update(
                spreadsheetId=self._sheet_id, range=f'{tab}!A{row_num}:{last_col}{row_num}',
                valueInputOption='RAW', body={'values': [self._dict_to_row(tab, new_dict)]},
            ).execute()
            self._invalidate(tab)
            return new_dict
        raise ConflictError(f'{tab}:{id_value} could not be written after {retries} attempts')

    # ---- plots --------------------------------------------------------------

    def get_plots(self):
        rows = [self._row_to_dict('Plots', r) for r in self._get_rows('Plots')]
        for r in rows:
            r['trees'] = int(r['trees'] or 0)
            r['area'] = float(r['area'] or 0)
            r['health'] = int(r['health'] or 0)
            r['lastVisit'] = int(r['lastVisit'] or 0)
            r['taskIds'] = r['taskIds'].split(',') if r['taskIds'] else []
        return rows

    def update_plot(self, plot_id, patch):
        def mutate(current):
            merged = {**current, **{k: v for k, v in patch.items()}}
            if 'taskIds' in patch and isinstance(patch['taskIds'], list):
                merged['taskIds'] = ','.join(patch['taskIds'])
            return merged
        result = self._write_row_with_lock('Plots', plot_id, mutate)
        result['taskIds'] = result['taskIds'].split(',') if result['taskIds'] else []
        return result

    def add_plot(self, data):
        with self._lock:
            self._invalidate('Plots')
            existing = {p['id'] for p in self.get_plots()}
            new_id = next((c for c in string.ascii_uppercase if c not in existing), None)
            if new_id is None:
                raise ValueError('ไม่มีตัวอักษรว่างสำหรับแปลงใหม่ (เกิน 26 แปลง)')
            plot = {
                'id': new_id, 'name': data.get('name') or f'แปลง {new_id}',
                'variety': data.get('variety', ''), 'trees': int(data.get('trees', 0)),
                'area': float(data.get('area', 0)), 'health': int(data.get('health', 100)),
                'lastVisit': 0, 'taskIds': ','.join(data.get('taskIds') or ['photo']),
                'updatedAt': now_iso(),
            }
            self._append_row('Plots', self._dict_to_row('Plots', plot))
            plot['taskIds'] = plot['taskIds'].split(',')
            return plot

    def delete_plot(self, plot_id):
        row_num, _ = self._find_row('Plots', plot_id)
        if row_num is None:
            raise KeyError(plot_id)
        prefix = f'{plot_id}-'
        for row in list(self._get_rows('Assignments')):
            d = self._row_to_dict('Assignments', row)
            if d['key'].startswith(prefix):
                r, _ = self._find_row('Assignments', d['key'])
                if r:
                    self._delete_row('Assignments', r)
        # Plots tab is unaffected by assignment deletions above — row_num is still valid.
        self._delete_row('Plots', row_num)

    # ---- workers --------------------------------------------------------------

    def get_workers(self):
        return [self._row_to_dict('Workers', r) for r in self._get_rows('Workers')]

    def update_worker(self, worker_id, patch):
        return self._write_row_with_lock('Workers', worker_id, lambda cur: {**cur, **patch})

    def add_worker(self, data, default_pin_hash):
        with self._lock:
            self._invalidate('Workers')
            existing = {w['id'] for w in self.get_workers()}
            n = 1
            while f'w{n}' in existing:
                n += 1
            new_id = f'w{n}'
            worker = {
                'id': new_id, 'name': data.get('name') or new_id, 'role': data.get('role', ''),
                'avatar': data.get('avatar', '🧑‍🌾'), 'color': data.get('color', 'bg-blue-500'),
                'avatarImg': data.get('avatarImg', ''), 'updatedAt': now_iso(),
            }
            self._append_row('Workers', self._dict_to_row('Workers', worker))
            self._append_row('Users', self._dict_to_row('Users', {
                'id': new_id, 'name': worker['name'], 'role': 'worker', 'workerId': new_id,
                'pinHash': default_pin_hash, 'mustChangePin': 'true', 'updatedAt': now_iso(),
            }))
            return worker

    def delete_worker(self, worker_id):
        with self._lock:
            row_num, _ = self._find_row('Workers', worker_id)
            if row_num is None:
                raise KeyError(worker_id)
            # Clean up assignments before removing the worker row so observers
            # never see a worker that has no user/worker record.
            for row in list(self._get_rows('Assignments')):
                d = self._row_to_dict('Assignments', row)
                ids = [w for w in d.get('workerIds', '').split(',') if w]
                if worker_id not in ids:
                    continue
                ids.remove(worker_id)
                r, _ = self._find_row('Assignments', d['key'])
                if ids:
                    self._write_row_with_lock('Assignments', d['key'], lambda cur, ids=ids: {**cur, 'workerIds': ','.join(ids)})
                elif r:
                    self._delete_row('Assignments', r)
            self._delete_row('Workers', row_num)
            urow, _ = self._find_row('Users', worker_id)
            if urow:
                self._delete_row('Users', urow)

    # ---- assignments --------------------------------------------------------------

    def get_assignments(self):
        out = {}
        for row in self._get_rows('Assignments'):
            d = self._row_to_dict('Assignments', row)
            ids = [w for w in d.get('workerIds', '').split(',') if w]
            if ids:
                out[d['key']] = ids
        return out

    def toggle_assignment(self, key, worker_id):
        with self._lock:
            self._invalidate('Assignments')
            row_num, current = self._find_row('Assignments', key)
            if row_num is None:
                self._append_row('Assignments', self._dict_to_row('Assignments', {
                    'key': key, 'workerIds': worker_id, 'updatedAt': now_iso(),
                }))
                return [worker_id]

        def mutate(cur):
            ids = [w for w in cur.get('workerIds', '').split(',') if w]
            if worker_id in ids:
                ids.remove(worker_id)
            else:
                ids.append(worker_id)
            return {**cur, 'workerIds': ','.join(ids)}
        result = self._write_row_with_lock('Assignments', key, mutate)
        return [w for w in result['workerIds'].split(',') if w]

    # ---- task log / done / points --------------------------------------------------------------

    def toggle_task(self, key, plot_id, worker_ids, actor_id, photo_url=None):
        worker_ids = worker_ids or []
        current = self.get_done_state().get(key, False)
        new_done = not current
        points_delta = (10 if new_done else -10) if worker_ids else 0
        entry = {
            'id': str(uuid.uuid4()), 'ts': now_iso(), 'key': key, 'plotId': plot_id,
            'workerIds': ','.join(worker_ids), 'actorId': actor_id,
            'action': 'done' if new_done else 'undone', 'pointsDelta': points_delta,
            'photoUrl': photo_url or '',
        }
        self._append_row('TaskLog', self._dict_to_row('TaskLog', entry))
        return {'done': new_done, 'pointsDelta': points_delta, 'workerIds': worker_ids, 'photoUrl': entry['photoUrl']}

    def _all_task_log_entries(self):
        out = []
        for r in self._get_rows('TaskLog'):
            d = self._row_to_dict('TaskLog', r)
            d['workerIds'] = [w for w in d.get('workerIds', '').split(',') if w]
            out.append(d)
        return out

    def get_done_state(self):
        """See MockStore._compute_done_state: 'done' means the latest log
        entry for that key is a 'done' action dated today, so recurring
        chores reset daily even though TaskLog itself is permanent."""
        today = local_today()
        state = {}
        for entry in self._all_task_log_entries():
            state[entry['key']] = entry['action'] == 'done' and ts_to_local_date(entry['ts']) == today
        return state

    def get_photos(self):
        today = local_today()
        photos = {}
        for entry in self._all_task_log_entries():
            if ts_to_local_date(entry['ts']) != today:
                continue
            if entry['action'] == 'done' and entry.get('photoUrl'):
                photos[entry['key']] = entry['photoUrl']
            elif entry['action'] == 'undone':
                photos.pop(entry['key'], None)
        return photos

    def get_points(self):
        totals = {w['id']: 0 for w in self.get_workers()}
        for entry in self._all_task_log_entries():
            for wid in entry.get('workerIds', []):
                if wid in totals:
                    totals[wid] += int(entry.get('pointsDelta') or 0)
        return totals

    def get_task_log(self, limit=200):
        return self._all_task_log_entries()[-limit:]

    # ---- users --------------------------------------------------------------

    def get_users(self):
        return [self._row_to_dict('Users', r) for r in self._get_rows('Users')]

    def get_user(self, user_id):
        _, d = self._find_row('Users', user_id)
        return d

    def set_user_pin(self, user_id, pin_hash):
        self._write_row_with_lock('Users', user_id, lambda cur: {**cur, 'pinHash': pin_hash, 'mustChangePin': 'false'})

    # ---- audit --------------------------------------------------------------

    def append_audit(self, entry):
        entry = dict(entry)
        entry.setdefault('id', str(uuid.uuid4()))
        entry.setdefault('ts', now_iso())
        for k in ('before', 'after'):
            if k in entry and not isinstance(entry[k], str):
                entry[k] = json.dumps(entry[k], ensure_ascii=False)
        self._append_row('AuditLog', self._dict_to_row('AuditLog', entry))

    def get_audit_log(self, limit=100):
        rows = [self._row_to_dict('AuditLog', r) for r in self._get_rows('AuditLog')]
        return rows[-limit:][::-1]

    # ---- task defs --------------------------------------------------------------

    def get_task_defs(self):
        return [self._row_to_dict('TaskDefs', r) for r in self._get_rows('TaskDefs')]

    def set_task_defs(self, defs):
        with self._lock:
            for row in list(self._get_rows('TaskDefs')):
                d = self._row_to_dict('TaskDefs', row)
                r, _ = self._find_row('TaskDefs', d['id'])
                if r:
                    self._delete_row('TaskDefs', r)
            for def_ in defs:
                self._append_row('TaskDefs', self._dict_to_row('TaskDefs', {**def_, 'updatedAt': now_iso()}))

    # ---- local shared data (warehouse / calendar / sales) ----------------------

    def get_local_data(self):
        row_num, d = self._find_row('LocalData', 'main')
        if d is None:
            return {}
        try:
            return json.loads(d.get('value', '{}') or '{}')
        except (json.JSONDecodeError, TypeError):
            return {}

    def set_local_data(self, data):
        with self._lock:
            value_str = json.dumps(data, ensure_ascii=False)
            row_num, existing = self._find_row('LocalData', 'main')
            new_row = self._dict_to_row('LocalData', {'key': 'main', 'value': value_str, 'updatedAt': now_iso()})
            if row_num is None:
                self._append_row('LocalData', new_row)
            else:
                header, _ = SCHEMAS['LocalData']
                last_col = chr(ord('A') + len(header) - 1)
                self._values().update(
                    spreadsheetId=self._sheet_id,
                    range=f'LocalData!A{row_num}:{last_col}{row_num}',
                    valueInputOption='RAW',
                    body={'values': [new_row]},
                ).execute()
                self._invalidate('LocalData')
