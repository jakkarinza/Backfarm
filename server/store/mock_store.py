import string
import threading
import uuid

from ..auth import hash_pin
from .base import DataStore
from .utils import now_iso, local_today, ts_to_local_date


SEED_PLOTS = [
    {'id': 'A', 'name': 'แปลง A', 'variety': 'หมอนทอง', 'trees': 120, 'area': 45, 'health': 92, 'lastVisit': 1, 'taskIds': ['harvest', 'photo']},
    {'id': 'B', 'name': 'แปลง B', 'variety': 'ก้านยาว', 'trees': 95, 'area': 38, 'health': 55, 'lastVisit': 8, 'taskIds': ['water', 'pest', 'photo']},
    {'id': 'C', 'name': 'แปลง C', 'variety': 'ชะนี', 'trees': 80, 'area': 30, 'health': 78, 'lastVisit': 3, 'taskIds': ['fertilizer', 'photo']},
    {'id': 'D', 'name': 'แปลง D', 'variety': 'หมอนทอง', 'trees': 150, 'area': 55, 'health': 38, 'lastVisit': 12, 'taskIds': ['water', 'fertilizer', 'pest', 'photo']},
    {'id': 'E', 'name': 'แปลง E', 'variety': 'พวงมณี', 'trees': 60, 'area': 22, 'health': 96, 'lastVisit': 0, 'taskIds': ['photo']},
    {'id': 'F', 'name': 'แปลง F', 'variety': 'หมอนทอง', 'trees': 110, 'area': 42, 'health': 70, 'lastVisit': 5, 'taskIds': ['pest', 'photo']},
    {'id': 'G', 'name': 'แปลง G', 'variety': 'ก้านยาว', 'trees': 85, 'area': 32, 'health': 64, 'lastVisit': 6, 'taskIds': ['water', 'photo']},
    {'id': 'H', 'name': 'แปลง H', 'variety': 'ชะนี', 'trees': 100, 'area': 40, 'health': 89, 'lastVisit': 2, 'taskIds': ['harvest', 'photo']},
]

SEED_WORKERS = [
    {'id': 'w1', 'name': 'สมชาย', 'role': 'หัวหน้าทีม ดูแลแปลง A-B', 'avatar': '👨‍🌾', 'color': 'bg-blue-500'},
    {'id': 'w2', 'name': 'มาลี', 'role': 'ดูแลแปลง B-C-G', 'avatar': '👩‍🌾', 'color': 'bg-rose-500'},
    {'id': 'w3', 'name': 'บุญมี', 'role': 'เร่งฟื้นฟูแปลง D', 'avatar': '👨‍🌾', 'color': 'bg-emerald-500'},
    {'id': 'w4', 'name': 'ประยงค์', 'role': 'ดูแลแปลง F-G-H', 'avatar': '👨‍🌾', 'color': 'bg-violet-500'},
    {'id': 'w5', 'name': 'ดารณี', 'role': 'ตรวจสภาพทั่วสวน', 'avatar': '👩‍🌾', 'color': 'bg-amber-500'},
]

SEED_ASSIGNMENTS = {
    'A-harvest': ['w1'], 'A-photo': ['w1'],
    'B-water': ['w1'], 'B-pest': ['w1'], 'B-photo': ['w2'],
    'C-fertilizer': ['w2'], 'C-photo': ['w2'],
    'D-water': ['w3'], 'D-fertilizer': ['w3'], 'D-pest': ['w3'], 'D-photo': ['w3'],
    'E-photo': ['w5'],
    'F-pest': ['w4'], 'F-photo': ['w4'],
    'G-water': ['w2'], 'G-photo': ['w4'],
    'H-harvest': ['w4'], 'H-photo': ['w5'],
}


class MockStore(DataStore):
    """In-memory store. Used for local dev and tests; mirrors SheetsStore's
    interface exactly so the API layer is identical regardless of backend."""

    def __init__(self, default_owner_pin: str = '0000', default_worker_pin: str = '1234'):
        self._lock = threading.RLock()
        self._plots = {p['id']: dict(p) for p in SEED_PLOTS}
        self._workers = {w['id']: dict(w) for w in SEED_WORKERS}
        self._assignments = {k: list(v) for k, v in SEED_ASSIGNMENTS.items()}
        self._task_log: list[dict] = []
        self._audit_log: list[dict] = []
        self._task_defs: list[dict] = []
        self._local_data: dict = {}

        self._users = {
            'owner': {
                'id': 'owner', 'name': 'เจ้าของสวน', 'role': 'owner', 'workerId': None,
                'pinHash': hash_pin(default_owner_pin), 'mustChangePin': True,
            }
        }
        for w in SEED_WORKERS:
            self._users[w['id']] = {
                'id': w['id'], 'name': w['name'], 'role': 'worker', 'workerId': w['id'],
                'pinHash': hash_pin(default_worker_pin), 'mustChangePin': True,
            }

    # -- plots --
    def get_plots(self):
        with self._lock:
            return [dict(p) for p in self._plots.values()]

    def update_plot(self, plot_id, patch):
        with self._lock:
            if plot_id not in self._plots:
                raise KeyError(plot_id)
            self._plots[plot_id].update(patch)
            return dict(self._plots[plot_id])

    def add_plot(self, data):
        with self._lock:
            new_id = next((c for c in string.ascii_uppercase if c not in self._plots), None)
            if new_id is None:
                raise ValueError('ไม่มีตัวอักษรว่างสำหรับแปลงใหม่ (เกิน 26 แปลง)')
            plot = {
                'id': new_id, 'name': data.get('name') or f'แปลง {new_id}',
                'variety': data.get('variety', ''), 'trees': int(data.get('trees', 0)),
                'area': float(data.get('area', 0)), 'health': int(data.get('health', 100)),
                'lastVisit': 0, 'taskIds': data.get('taskIds') or ['photo'],
            }
            self._plots[new_id] = plot
            return dict(plot)

    def delete_plot(self, plot_id):
        with self._lock:
            if plot_id not in self._plots:
                raise KeyError(plot_id)
            del self._plots[plot_id]
            prefix = f'{plot_id}-'
            self._assignments = {k: v for k, v in self._assignments.items() if not k.startswith(prefix)}

    # -- workers --
    def get_workers(self):
        with self._lock:
            return [dict(w) for w in self._workers.values()]

    def update_worker(self, worker_id, patch):
        with self._lock:
            if worker_id not in self._workers:
                raise KeyError(worker_id)
            self._workers[worker_id].update(patch)
            return dict(self._workers[worker_id])

    def add_worker(self, data, default_pin_hash):
        with self._lock:
            n = 1
            while f'w{n}' in self._workers:
                n += 1
            new_id = f'w{n}'
            worker = {
                'id': new_id, 'name': data.get('name') or new_id, 'role': data.get('role', ''),
                'avatar': data.get('avatar', '🧑‍🌾'), 'color': data.get('color', 'bg-blue-500'),
                'avatarImg': data.get('avatarImg', ''),
            }
            self._workers[new_id] = worker
            self._users[new_id] = {
                'id': new_id, 'name': worker['name'], 'role': 'worker', 'workerId': new_id,
                'pinHash': default_pin_hash, 'mustChangePin': True,
            }
            return dict(worker)

    def delete_worker(self, worker_id):
        with self._lock:
            if worker_id not in self._workers:
                raise KeyError(worker_id)
            del self._workers[worker_id]
            self._users.pop(worker_id, None)
            for key in list(self._assignments.keys()):
                if worker_id in self._assignments[key]:
                    self._assignments[key] = [w for w in self._assignments[key] if w != worker_id]
                    if not self._assignments[key]:
                        del self._assignments[key]

    # -- assignments --
    def get_assignments(self):
        with self._lock:
            return {k: list(v) for k, v in self._assignments.items() if v}

    def toggle_assignment(self, key, worker_id):
        with self._lock:
            current = list(self._assignments.get(key, []))
            if worker_id in current:
                current.remove(worker_id)
            else:
                current.append(worker_id)
            if current:
                self._assignments[key] = current
            else:
                self._assignments.pop(key, None)
            return list(current)

    # -- task log / done / points --
    def toggle_task(self, key, plot_id, worker_ids, actor_id, photo_url=None):
        with self._lock:
            worker_ids = worker_ids or []
            current = self._compute_done_state().get(key, False)
            new_done = not current
            points_delta = 10 if new_done else -10
            entry = {
                'id': str(uuid.uuid4()), 'key': key, 'plotId': plot_id,
                'workerIds': list(worker_ids), 'actorId': actor_id,
                'action': 'done' if new_done else 'undone',
                'pointsDelta': points_delta if worker_ids else 0, 'ts': now_iso(),
                'photoUrl': photo_url or '',
            }
            self._task_log.append(entry)
            return {'done': new_done, 'pointsDelta': entry['pointsDelta'], 'workerIds': list(worker_ids), 'photoUrl': entry['photoUrl']}

    def _compute_done_state(self):
        """'Done' means the most recent log entry for that key is a 'done'
        action *today* — recurring chores (watering, etc.) reset every day
        even though the log itself is permanent for audit/points history."""
        today = local_today()
        state = {}
        for entry in self._task_log:
            state[entry['key']] = entry['action'] == 'done' and ts_to_local_date(entry['ts']) == today
        return state

    def get_done_state(self):
        with self._lock:
            return self._compute_done_state()

    def get_photos(self):
        with self._lock:
            today = local_today()
            photos = {}
            for entry in self._task_log:
                if ts_to_local_date(entry['ts']) != today:
                    continue
                if entry['action'] == 'done' and entry.get('photoUrl'):
                    photos[entry['key']] = entry['photoUrl']
                elif entry['action'] == 'undone':
                    photos.pop(entry['key'], None)
            return photos

    def get_points(self):
        with self._lock:
            totals = {w_id: 0 for w_id in self._workers}
            for entry in self._task_log:
                for wid in entry.get('workerIds', []):
                    if wid in totals:
                        totals[wid] += entry['pointsDelta']
            return totals

    def get_task_log(self, limit=200):
        with self._lock:
            return list(self._task_log[-limit:])

    # -- users --
    def get_users(self):
        with self._lock:
            return [dict(u) for u in self._users.values()]

    def get_user(self, user_id):
        with self._lock:
            u = self._users.get(user_id)
            return dict(u) if u else None

    def set_user_pin(self, user_id, pin_hash):
        with self._lock:
            if user_id not in self._users:
                raise KeyError(user_id)
            self._users[user_id]['pinHash'] = pin_hash
            self._users[user_id]['mustChangePin'] = False

    # -- audit --
    def append_audit(self, entry):
        with self._lock:
            entry = dict(entry)
            entry.setdefault('id', str(uuid.uuid4()))
            entry.setdefault('ts', now_iso())
            self._audit_log.append(entry)

    def get_audit_log(self, limit=100):
        with self._lock:
            return list(self._audit_log[-limit:][::-1])

    # -- task defs --
    def get_task_defs(self):
        with self._lock:
            return list(self._task_defs)

    def set_task_defs(self, defs):
        with self._lock:
            self._task_defs = list(defs)

    def get_local_data(self):
        with self._lock:
            return dict(self._local_data)

    def set_local_data(self, data):
        with self._lock:
            self._local_data = dict(data)
