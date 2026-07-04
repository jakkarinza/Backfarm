import base64
import re
import uuid

import cloudinary
import cloudinary.uploader
from flask import Flask, request, jsonify, g, send_from_directory

from . import config
from .store import create_store, ConflictError
from .auth import hash_pin, verify_pin, issue_token, require_auth, require_owner

TASK_LIBRARY = [
    {'id': 'water', 'icon': '💧', 'label': 'ให้น้ำ', 'bg': 'bg-sky-100'},
    {'id': 'fertilizer', 'icon': '🌱', 'label': 'ใส่ปุ๋ย', 'bg': 'bg-lime-100'},
    {'id': 'pest', 'icon': '🐛', 'label': 'ตรวจแมลง', 'bg': 'bg-red-100'},
    {'id': 'harvest', 'icon': '⭐', 'label': 'เก็บผล', 'bg': 'bg-amber-100'},
    {'id': 'photo', 'icon': '📷', 'label': 'ถ่ายรูป', 'bg': 'bg-stone-100'},
]

ALLOWED_STATIC_FILES = {
    'durian-farm-app.html', 'manifest.json', 'sw.js',
    'icon-192.png', 'icon-512.png', 'logo.png',
}

ALLOWED_ICON_NAMES = {
    'home', 'team', 'cal', 'store', 'coin', 'water',
    'plant', 'bug', 'star', 'cam', 'tree', 'durian',
}

ALLOWED_FONT_FILES = {'TA 8 bit.ttf', 'TA 8 bit.otf'}

# React/Babel/Tailwind used to load from a CDN on every page view. On a farm
# with weak or no internet uplink (the WiFi only needs to reach the LAN
# server, not the internet) those requests silently fail and the page shows
# its background color with nothing else — no error, just blank. Vendoring
# them here means the app only ever needs the LAN connection.
ALLOWED_VENDOR_FILES = {
    'react.development.js', 'react-dom.development.js',
    'babel.min.js', 'tailwind.js',
}

ALLOWED_SELF_EDIT_WORKER_FIELDS = {'avatar', 'color', 'avatarImg'}

ALLOWED_IMAGE_TYPES = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
UPLOAD_FILENAME_RE = re.compile(r'^[0-9a-f]{32}\.(jpg|png|webp)$')


def _truthy(v) -> bool:
    return v is True or str(v).lower() == 'true'


def create_app(store=None):
    app = Flask(__name__, static_folder=None)
    store = store or create_store()

    @app.errorhandler(KeyError)
    def _not_found(e):
        return jsonify({'error': f'not found: {e}'}), 404

    @app.errorhandler(ConflictError)
    def _conflict(e):
        return jsonify({'error': str(e)}), 409

    def _audit(action, target, *, before=None, after=None):
        """Append an audit-log entry for the current request actor."""
        entry = {'actorId': g.user['sub'], 'actorName': g.user.get('name'), 'action': action, 'target': target}
        if before is not None:
            entry['before'] = before
        if after is not None:
            entry['after'] = after
        store.append_audit(entry)

    # ---- static frontend ----------------------------------------------------

    @app.get('/')
    def index():
        return send_from_directory(config.BASE_DIR, 'durian-farm-app.html')

    @app.get('/<path:filename>')
    def static_files(filename):
        if filename not in ALLOWED_STATIC_FILES:
            return jsonify({'error': 'not found'}), 404
        return send_from_directory(config.BASE_DIR, filename)

    @app.get('/icons/<name>.png')
    def icon_files(name):
        if name not in ALLOWED_ICON_NAMES:
            return jsonify({'error': 'not found'}), 404
        return send_from_directory(config.BASE_DIR / 'icons', f'{name}.png')

    @app.get('/vendor/<filename>')
    def vendor_files(filename):
        if filename not in ALLOWED_VENDOR_FILES:
            return jsonify({'error': 'not found'}), 404
        return send_from_directory(config.BASE_DIR / 'vendor', filename)

    @app.get('/fonts/<path:filename>')
    def font_files(filename):
        if filename not in ALLOWED_FONT_FILES:
            return jsonify({'error': 'not found'}), 404
        return send_from_directory(config.BASE_DIR, filename)

    @app.get('/uploads/<filename>')
    @require_auth
    def serve_upload(filename):
        if not UPLOAD_FILENAME_RE.match(filename):
            return jsonify({'error': 'not found'}), 404
        return send_from_directory(config.BASE_DIR / 'uploads', filename)

    # ---- photo upload ----------------------------------------------------

    if config.CLOUDINARY_URL:
        cloudinary.config(cloudinary_url=config.CLOUDINARY_URL)

    @app.post('/api/upload')
    @require_auth
    def upload_photo():
        body = request.get_json(force=True) or {}
        data_field = body.get('data', '')
        m = re.match(r'^data:(image/\w+);base64,(.+)$', data_field)
        if not m or m.group(1) not in ALLOWED_IMAGE_TYPES:
            return jsonify({'error': 'ไฟล์ต้องเป็นรูปภาพ (jpg/png/webp)'}), 400
        try:
            raw = base64.b64decode(m.group(2))
        except Exception:
            return jsonify({'error': 'ไฟล์เสีย อ่านไม่ได้'}), 400
        if len(raw) > MAX_UPLOAD_BYTES:
            return jsonify({'error': 'ไฟล์ใหญ่เกิน 8MB'}), 400

        if config.CLOUDINARY_URL:
            result = cloudinary.uploader.upload(data_field, folder='durian-farm')
            return jsonify({'url': result['secure_url']}), 201

        ext = ALLOWED_IMAGE_TYPES[m.group(1)]
        filename = f'{uuid.uuid4().hex}.{ext}'
        uploads_dir = config.BASE_DIR / 'uploads'
        uploads_dir.mkdir(exist_ok=True)
        (uploads_dir / filename).write_bytes(raw)
        return jsonify({'url': f'/uploads/{filename}'}), 201

    # ---- health ----------------------------------------------------

    @app.get('/api/health')
    def health():
        return jsonify({'ok': True, 'backend': config.STORE_BACKEND})

    # ---- auth ----------------------------------------------------

    @app.get('/api/users-public')
    def users_public():
        return jsonify([{'id': u['id'], 'name': u['name'], 'role': u['role']} for u in store.get_users()])

    @app.post('/api/login')
    def login():
        body = request.get_json(force=True) or {}
        user = store.get_user(body.get('userId') or '')
        if not user or not verify_pin(body.get('pin') or '', user.get('pinHash')):
            return jsonify({'error': 'รหัสไม่ถูกต้อง'}), 401
        token = issue_token(user)
        resp = jsonify({
            'token': token,
            'user': {
                'id': user['id'], 'name': user['name'], 'role': user['role'],
                'workerId': user.get('workerId') or None,
                'mustChangePin': _truthy(user.get('mustChangePin')),
            },
        })
        resp.set_cookie('session', token, httponly=True, samesite='Lax',
                         max_age=config.SESSION_TTL_HOURS * 3600)
        return resp

    @app.post('/api/logout')
    def logout():
        resp = jsonify({'ok': True})
        resp.delete_cookie('session')
        return resp

    @app.get('/api/me')
    @require_auth
    def me():
        return jsonify(g.user)

    @app.post('/api/change-pin')
    @require_auth
    def change_pin():
        body = request.get_json(force=True) or {}
        new_pin = body.get('newPin') or ''
        if len(new_pin) < 4:
            return jsonify({'error': 'PIN ต้องมีอย่างน้อย 4 หลัก'}), 400
        user = store.get_user(g.user['sub'])
        if not verify_pin(body.get('oldPin') or '', user.get('pinHash')):
            return jsonify({'error': 'PIN เดิมไม่ถูกต้อง'}), 401
        store.set_user_pin(g.user['sub'], hash_pin(new_pin))
        return jsonify({'ok': True})

    # ---- bootstrap state ----------------------------------------------------

    @app.get('/api/state')
    @require_auth
    def get_state():
        return jsonify({
            'plots': store.get_plots(),
            'workers': store.get_workers(),
            'assignments': store.get_assignments(),
            'done': store.get_done_state(),
            'points': store.get_points(),
            'photos': store.get_photos(),
            'taskDefs': store.get_task_defs(),
            'me': {
                'id': g.user['sub'], 'role': g.user['role'],
                'workerId': g.user.get('workerId'), 'name': g.user.get('name'),
            },
        })

    # ---- plots ----------------------------------------------------

    @app.patch('/api/plots/<plot_id>')
    @require_auth
    @require_owner
    def patch_plot(plot_id):
        patch = request.get_json(force=True) or {}
        before = next((p for p in store.get_plots() if p['id'] == plot_id), None)
        if before is None:
            raise KeyError(plot_id)
        updated = store.update_plot(plot_id, patch)
        _audit('update_plot', plot_id, before=before, after=updated)
        return jsonify(updated)

    @app.post('/api/plots')
    @require_auth
    @require_owner
    def create_plot():
        data = request.get_json(force=True) or {}
        if not (data.get('name') or '').strip():
            return jsonify({'error': 'ต้องใส่ชื่อแปลง'}), 400
        plot = store.add_plot(data)
        _audit('add_plot', plot['id'], after=plot)
        return jsonify(plot), 201

    @app.delete('/api/plots/<plot_id>')
    @require_auth
    @require_owner
    def remove_plot(plot_id):
        before = next((p for p in store.get_plots() if p['id'] == plot_id), None)
        if before is None:
            raise KeyError(plot_id)
        store.delete_plot(plot_id)
        _audit('delete_plot', plot_id, before=before)
        return jsonify({'ok': True})

    # ---- workers ----------------------------------------------------

    @app.patch('/api/workers/<worker_id>')
    @require_auth
    def patch_worker(worker_id):
        patch = request.get_json(force=True) or {}
        is_owner = g.user['role'] == 'owner'
        is_self = g.user.get('workerId') == worker_id
        if not is_owner and not is_self:
            return jsonify({'error': 'forbidden'}), 403
        if not is_owner:
            patch = {k: v for k, v in patch.items() if k in ALLOWED_SELF_EDIT_WORKER_FIELDS}
            if not patch:
                return jsonify({'error': 'no editable fields'}), 400
        before = next((w for w in store.get_workers() if w['id'] == worker_id), None)
        if before is None:
            raise KeyError(worker_id)
        updated = store.update_worker(worker_id, patch)
        _audit('update_worker', worker_id, before=before, after=updated)
        return jsonify(updated)

    @app.post('/api/workers')
    @require_auth
    @require_owner
    def create_worker():
        data = request.get_json(force=True) or {}
        if not (data.get('name') or '').strip():
            return jsonify({'error': 'ต้องใส่ชื่อคนงาน'}), 400
        worker = store.add_worker(data, hash_pin(config.DEFAULT_WORKER_PIN))
        _audit('add_worker', worker['id'], after=worker)
        return jsonify(worker), 201

    @app.delete('/api/workers/<worker_id>')
    @require_auth
    @require_owner
    def remove_worker(worker_id):
        before = next((w for w in store.get_workers() if w['id'] == worker_id), None)
        if before is None:
            raise KeyError(worker_id)
        store.delete_worker(worker_id)
        _audit('delete_worker', worker_id, before=before)
        return jsonify({'ok': True})

    # ---- assignments ----------------------------------------------------

    @app.post('/api/assignments/toggle')
    @require_auth
    def toggle_assignment():
        """Add/remove one worker from a task's assignee list.
        Owner can toggle anyone; a worker can only sign themself up or
        withdraw (cannot assign or remove a different worker)."""
        body = request.get_json(force=True) or {}
        key = body.get('key')
        worker_id = body.get('workerId')
        if not key or not worker_id:
            return jsonify({'error': 'key and workerId required'}), 400
        if g.user['role'] != 'owner' and g.user.get('workerId') != worker_id:
            return jsonify({'error': 'forbidden — มอบหมายได้แค่ตัวเอง'}), 403
        result = store.toggle_assignment(key, worker_id)
        _audit('toggle_assignment', key, after={'workerIds': result})
        return jsonify({'key': key, 'workerIds': result})

    # ---- task completion ----------------------------------------------------

    @app.post('/api/tasks/toggle')
    @require_auth
    def toggle_task():
        body = request.get_json(force=True) or {}
        key = body.get('key') or ''
        if '-' not in key:
            return jsonify({'error': 'invalid key'}), 400
        plot_id = key.split('-')[0]
        assigned_workers = store.get_assignments().get(key, [])
        is_assigned = g.user.get('workerId') in assigned_workers
        if g.user['role'] != 'owner' and not is_assigned:
            return jsonify({'error': 'forbidden — งานนี้ไม่ได้มอบหมายให้คุณ'}), 403
        photo_url = body.get('photoUrl')
        if photo_url and not UPLOAD_FILENAME_RE.match(photo_url.rsplit('/', 1)[-1]):
            return jsonify({'error': 'invalid photoUrl'}), 400
        result = store.toggle_task(key, plot_id, assigned_workers, g.user['sub'], photo_url=photo_url)
        _audit('toggle_task', key, after=result)
        return jsonify(result)

    # ---- notifications ----------------------------------------------------

    @app.get('/api/notifications')
    @require_auth
    def notifications():
        plots = store.get_plots()
        done = store.get_done_state()
        notes = []
        for p in plots:
            pending = [t for t in p['taskIds'] if not done.get(f"{p['id']}-{t}")]
            if pending:
                notes.append({
                    'type': 'task', 'plotId': p['id'], 'plotName': p['name'],
                    'message': f"{p['name']} มีงานค้าง {len(pending)} รายการ", 'severity': 'info',
                })
            if p['health'] < 50:
                notes.append({
                    'type': 'health', 'plotId': p['id'], 'plotName': p['name'],
                    'message': f"{p['name']} สุขภาพต่ำ ({p['health']}%)", 'severity': 'warning',
                })
            if p['lastVisit'] > 7:
                notes.append({
                    'type': 'visit', 'plotId': p['id'], 'plotName': p['name'],
                    'message': f"{p['name']} ไม่มีคนเข้ามา {p['lastVisit']} วัน", 'severity': 'danger',
                })
        return jsonify(notes)

    # ---- reports ----------------------------------------------------

    @app.get('/api/reports/summary')
    @require_auth
    def reports_summary():
        plots = store.get_plots()
        workers = store.get_workers()
        done = store.get_done_state()
        points = store.get_points()
        log = store.get_task_log(limit=1000)

        total_tasks = sum(len(p['taskIds']) for p in plots)
        done_tasks = sum(1 for p in plots for t in p['taskIds'] if done.get(f"{p['id']}-{t}"))
        avg_health = round(sum(p['health'] for p in plots) / len(plots)) if plots else 0

        by_worker = []
        for w in workers:
            tasks_done = sum(1 for e in log if w['id'] in e.get('workerIds', []) and e.get('action') == 'done')
            by_worker.append({'workerId': w['id'], 'name': w['name'], 'tasksDone': tasks_done, 'points': points.get(w['id'], 0)})

        return jsonify({
            'totalTasks': total_tasks,
            'doneTasks': done_tasks,
            'avgHealth': avg_health,
            'plotsNeedingAttention': sum(1 for p in plots if p['health'] < 50),
            'byWorker': by_worker,
        })

    # ---- task defs ----------------------------------------------------

    BUILTIN_TASK_IDS = {'water', 'fertilizer', 'pest', 'harvest', 'photo'}

    @app.put('/api/task-defs')
    @require_auth
    @require_owner
    def put_task_defs():
        defs = request.get_json(force=True)
        if not isinstance(defs, list):
            return jsonify({'error': 'expected array'}), 400
        clean = []
        for d in defs:
            if not isinstance(d, dict) or not d.get('id') or not d.get('label'):
                return jsonify({'error': 'invalid task def'}), 400
            if d['id'] in BUILTIN_TASK_IDS:
                return jsonify({'error': f"cannot override built-in '{d['id']}'"}), 400
            clean.append({
                'id': str(d['id']), 'icon': str(d.get('icon', '❓'))[:8],
                'label': str(d.get('label', ''))[:50], 'bg': str(d.get('bg', 'bg-stone-100')),
            })
        store.set_task_defs(clean)
        return jsonify({'ok': True})

    # ---- local shared data (warehouse / calendar / sales) — owner-managed --------

    @app.get('/api/local-data')
    @require_auth
    @require_owner
    def get_local_data():
        return jsonify(store.get_local_data())

    @app.put('/api/local-data')
    @require_auth
    @require_owner
    def put_local_data():
        data = request.get_json(force=True)
        if not isinstance(data, dict):
            return jsonify({'error': 'expected object'}), 400
        allowed_keys = {'warehouse', 'calendarNotes', 'salesData'}
        clean = {k: v for k, v in data.items() if k in allowed_keys}
        store.set_local_data(clean)
        return jsonify({'ok': True})

    # ---- audit log (owner only) ----------------------------------------------------

    @app.get('/api/audit-log')
    @require_auth
    @require_owner
    def audit_log():
        return jsonify(store.get_audit_log(limit=200))

    app.extensions['store'] = store
    return app
