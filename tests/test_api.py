"""Run with:  python -m unittest discover -s tests -v
(from the project root; no pytest install required)
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import config
from server.app import create_app
from server.store.mock_store import MockStore

# smallest possible valid PNG (1x1 transparent), used to test the upload endpoint
TINY_PNG_DATA_URL = (
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQ'
    'VR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
)


def make_client():
    store = MockStore(default_owner_pin='0000', default_worker_pin='1234')
    app = create_app(store=store)
    return app.test_client(), store


def login(client, user_id, pin):
    resp = client.post('/api/login', json={'userId': user_id, 'pin': pin})
    return resp


def auth_header(token):
    return {'Authorization': f'Bearer {token}'}


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.client, self.store = make_client()

    def test_owner_login_succeeds_with_correct_pin(self):
        resp = login(self.client, 'owner', '0000')
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertEqual(body['user']['role'], 'owner')
        self.assertTrue(body['user']['mustChangePin'])
        self.assertIn('token', body)

    def test_worker_login_succeeds_with_correct_pin(self):
        resp = login(self.client, 'w1', '1234')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()['user']['role'], 'worker')

    def test_login_fails_with_wrong_pin(self):
        resp = login(self.client, 'w1', '0000')
        self.assertEqual(resp.status_code, 401)

    def test_login_fails_for_unknown_user(self):
        resp = login(self.client, 'nope', '0000')
        self.assertEqual(resp.status_code, 401)

    def test_unauthenticated_request_rejected(self):
        resp = self.client.get('/api/state')
        self.assertEqual(resp.status_code, 401)

    def test_change_pin_then_relogin_with_new_pin(self):
        token = login(self.client, 'w1', '1234').get_json()['token']
        resp = self.client.post('/api/change-pin', json={'oldPin': '1234', 'newPin': '5678'},
                                 headers=auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(login(self.client, 'w1', '1234').status_code, 401)
        self.assertEqual(login(self.client, 'w1', '5678').status_code, 200)

    def test_change_pin_rejects_wrong_old_pin(self):
        token = login(self.client, 'w1', '1234').get_json()['token']
        resp = self.client.post('/api/change-pin', json={'oldPin': 'wrong', 'newPin': '5678'},
                                 headers=auth_header(token))
        self.assertEqual(resp.status_code, 401)


class RoleGatingTests(unittest.TestCase):
    def setUp(self):
        self.client, self.store = make_client()
        self.owner_token = login(self.client, 'owner', '0000').get_json()['token']
        self.w1_token = login(self.client, 'w1', '1234').get_json()['token']
        self.w2_token = login(self.client, 'w2', '1234').get_json()['token']

    def test_worker_cannot_patch_plot(self):
        resp = self.client.patch('/api/plots/A', json={'health': 10}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 403)

    def test_owner_can_patch_plot(self):
        resp = self.client.patch('/api/plots/A', json={'health': 10}, headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()['health'], 10)

    def test_worker_cannot_assign_a_different_worker(self):
        resp = self.client.post('/api/assignments/toggle', json={'key': 'C-fertilizer', 'workerId': 'w3'},
                                 headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 403)

    def test_worker_can_self_assign_and_self_withdraw(self):
        h = auth_header(self.w1_token)
        resp = self.client.post('/api/assignments/toggle', json={'key': 'C-fertilizer', 'workerId': 'w1'}, headers=h)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('w1', resp.get_json()['workerIds'])
        # toggling again withdraws
        resp2 = self.client.post('/api/assignments/toggle', json={'key': 'C-fertilizer', 'workerId': 'w1'}, headers=h)
        self.assertNotIn('w1', resp2.get_json()['workerIds'])

    def test_owner_can_assign_any_worker(self):
        resp = self.client.post('/api/assignments/toggle', json={'key': 'C-fertilizer', 'workerId': 'w3'},
                                 headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('w3', resp.get_json()['workerIds'])

    def test_worker_cannot_toggle_unassigned_task(self):
        # A-harvest is assigned to w1 in seed data, not w2
        resp = self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=auth_header(self.w2_token))
        self.assertEqual(resp.status_code, 403)

    def test_worker_can_toggle_own_assigned_task(self):
        resp = self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()['done'])

    def test_worker_can_edit_own_avatar_but_not_name(self):
        resp = self.client.patch('/api/workers/w1', json={'avatar': '🧑‍🌾', 'name': 'ชื่อปลอม'},
                                  headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 200)
        updated = resp.get_json()
        self.assertEqual(updated['avatar'], '🧑‍🌾')
        self.assertNotEqual(updated['name'], 'ชื่อปลอม')

    def test_worker_cannot_edit_other_workers_profile(self):
        resp = self.client.patch('/api/workers/w2', json={'avatar': '🧑‍🌾'}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 403)

    def test_only_owner_sees_audit_log(self):
        self.assertEqual(self.client.get('/api/audit-log', headers=auth_header(self.w1_token)).status_code, 403)
        self.assertEqual(self.client.get('/api/audit-log', headers=auth_header(self.owner_token)).status_code, 200)


class TaskAndPointsTests(unittest.TestCase):
    def setUp(self):
        self.client, self.store = make_client()
        self.w1_token = login(self.client, 'w1', '1234').get_json()['token']
        self.owner_token = login(self.client, 'owner', '0000').get_json()['token']

    def test_toggle_awards_ten_points_to_assigned_worker(self):
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=auth_header(self.w1_token))
        points = self.client.get('/api/state', headers=auth_header(self.owner_token)).get_json()['points']
        self.assertEqual(points['w1'], 10)

    def test_toggling_twice_undoes_and_removes_points(self):
        h = auth_header(self.w1_token)
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=h)
        second = self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=h)
        self.assertFalse(second.get_json()['done'])
        points = self.client.get('/api/state', headers=h).get_json()['points']
        self.assertEqual(points['w1'], 0)

    def test_concurrent_toggles_on_different_keys_both_persist(self):
        """Regression check for the lost-update bug: two different task keys
        toggled back-to-back must both land, since each is its own log entry."""
        h = auth_header(self.w1_token)
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=h)
        self.client.post('/api/tasks/toggle', json={'key': 'A-photo'}, headers=h)
        done = self.client.get('/api/state', headers=h).get_json()['done']
        self.assertTrue(done['A-harvest'])
        self.assertTrue(done['A-photo'])

    def test_toggle_writes_audit_entry(self):
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=auth_header(self.w1_token))
        log = self.client.get('/api/audit-log', headers=auth_header(self.owner_token)).get_json()
        self.assertTrue(any(e['action'] == 'toggle_task' and e['target'] == 'A-harvest' for e in log))

    def test_invalid_key_format_rejected(self):
        resp = self.client.post('/api/tasks/toggle', json={'key': 'noplotid'}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 400)

    def test_task_done_yesterday_shows_not_done_today_but_points_persist(self):
        """Recurring chores (watering, etc.) must reset daily in the UI even
        though the log — and the points already earned — are permanent."""
        h = auth_header(self.w1_token)
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=h)
        # backdate that log entry to yesterday
        self.store._task_log[-1]['ts'] = '2020-01-01T00:00:00+00:00'
        state = self.client.get('/api/state', headers=h).get_json()
        self.assertFalse(state['done'].get('A-harvest', False))
        self.assertEqual(state['points']['w1'], 10)  # still earned, just not "today"

    def test_multi_assigned_task_credits_full_points_to_each_worker(self):
        owner_h = auth_header(self.owner_token)
        # D-water is seeded to w3 only; add w1 as a second collaborator
        self.client.post('/api/assignments/toggle', json={'key': 'D-water', 'workerId': 'w1'}, headers=owner_h)
        self.client.post('/api/tasks/toggle', json={'key': 'D-water'}, headers=owner_h)
        points = self.client.get('/api/state', headers=owner_h).get_json()['points']
        self.assertEqual(points['w1'], 10)
        self.assertEqual(points['w3'], 10)


class PlotWorkerCrudTests(unittest.TestCase):
    def setUp(self):
        self.client, self.store = make_client()
        self.owner_token = login(self.client, 'owner', '0000').get_json()['token']
        self.w1_token = login(self.client, 'w1', '1234').get_json()['token']

    def test_owner_can_add_plot_gets_next_free_letter(self):
        resp = self.client.post('/api/plots', json={'name': 'แปลง I', 'variety': 'พวงมณี', 'trees': 50, 'area': 20},
                                 headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 201)
        body = resp.get_json()
        self.assertEqual(body['id'], 'I')  # seed data already uses A-H
        self.assertEqual(body['taskIds'], ['photo'])

    def test_worker_cannot_add_plot(self):
        resp = self.client.post('/api/plots', json={'name': 'แปลง I'}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 403)

    def test_add_plot_requires_name(self):
        resp = self.client.post('/api/plots', json={}, headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 400)

    def test_owner_can_delete_plot_and_its_assignments(self):
        resp = self.client.delete('/api/plots/A', headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 200)
        plots = self.client.get('/api/state', headers=auth_header(self.owner_token)).get_json()
        self.assertNotIn('A', [p['id'] for p in plots['plots']])
        self.assertNotIn('A-harvest', plots['assignments'])

    def test_delete_unknown_plot_404s(self):
        resp = self.client.delete('/api/plots/ZZ', headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 404)

    def test_owner_can_add_worker_gets_next_free_id_and_default_pin(self):
        resp = self.client.post('/api/workers', json={'name': 'สมศรี', 'role': 'ทดสอบ'},
                                 headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 201)
        new_id = resp.get_json()['id']
        self.assertEqual(new_id, 'w6')  # seed data already has w1-w5
        # new worker can log in with the default PIN and is forced to change it
        login_resp = login(self.client, new_id, '1234')
        self.assertEqual(login_resp.status_code, 200)
        self.assertTrue(login_resp.get_json()['user']['mustChangePin'])

    def test_worker_cannot_add_worker(self):
        resp = self.client.post('/api/workers', json={'name': 'สมศรี'}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 403)

    def test_owner_can_delete_worker_removes_login_and_assignments(self):
        resp = self.client.delete('/api/workers/w1', headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 200)
        # can no longer log in
        self.assertEqual(login(self.client, 'w1', '1234').status_code, 401)
        # no longer appears as an assignee anywhere
        assignments = self.client.get('/api/state', headers=auth_header(self.owner_token)).get_json()['assignments']
        for ids in assignments.values():
            self.assertNotIn('w1', ids)


class ReportsAndNotificationsTests(unittest.TestCase):
    def setUp(self):
        self.client, self.store = make_client()
        self.owner_token = login(self.client, 'owner', '0000').get_json()['token']

    def test_reports_summary_shape(self):
        resp = self.client.get('/api/reports/summary', headers=auth_header(self.owner_token))
        body = resp.get_json()
        self.assertIn('totalTasks', body)
        self.assertIn('byWorker', body)
        self.assertEqual(len(body['byWorker']), 5)

    def test_reports_tasks_done_counts_correctly_per_worker(self):
        """Regression: TaskLog stores workerIds (list); byWorker.tasksDone must
        check membership in that list, not equality against a singular field
        that no longer exists on the entry."""
        w1_token = login(self.client, 'w1', '1234').get_json()['token']
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=auth_header(w1_token))
        resp = self.client.get('/api/reports/summary', headers=auth_header(self.owner_token))
        by_worker = {w['workerId']: w for w in resp.get_json()['byWorker']}
        self.assertEqual(by_worker['w1']['tasksDone'], 1)
        self.assertEqual(by_worker['w2']['tasksDone'], 0)

    def test_notifications_flag_low_health_plot(self):
        # seed plot D has health=38, well under the 50 threshold
        resp = self.client.get('/api/notifications', headers=auth_header(self.owner_token))
        notes = resp.get_json()
        self.assertTrue(any(n['plotId'] == 'D' and n['type'] == 'health' for n in notes))

    def test_notifications_flag_long_unvisited_plot(self):
        # seed plot D has lastVisit=12, over the 7-day threshold
        resp = self.client.get('/api/notifications', headers=auth_header(self.owner_token))
        notes = resp.get_json()
        self.assertTrue(any(n['plotId'] == 'D' and n['type'] == 'visit' for n in notes))


class PhotoUploadTests(unittest.TestCase):
    def setUp(self):
        self.client, self.store = make_client()
        self.owner_token = login(self.client, 'owner', '0000').get_json()['token']
        self.w1_token = login(self.client, 'w1', '1234').get_json()['token']
        self._written_files = []

    def tearDown(self):
        for name in self._written_files:
            (config.BASE_DIR / 'uploads' / name).unlink(missing_ok=True)

    def _upload(self, token, data_url=TINY_PNG_DATA_URL):
        resp = self.client.post('/api/upload', json={'data': data_url}, headers=auth_header(token))
        if resp.status_code == 201:
            self._written_files.append(resp.get_json()['url'].rsplit('/', 1)[-1])
        return resp

    def test_upload_requires_auth(self):
        # fresh client: self.client already carries a session cookie from
        # setUp()'s login() calls, which would mask a missing-auth bug here
        fresh_client, _ = make_client()
        resp = fresh_client.post('/api/upload', json={'data': TINY_PNG_DATA_URL})
        self.assertEqual(resp.status_code, 401)

    def test_upload_accepts_valid_image_and_file_exists_on_disk(self):
        resp = self._upload(self.owner_token)
        self.assertEqual(resp.status_code, 201)
        url = resp.get_json()['url']
        self.assertTrue(url.startswith('/uploads/'))
        filename = url.rsplit('/', 1)[-1]
        self.assertTrue((config.BASE_DIR / 'uploads' / filename).exists())

    def test_upload_rejects_non_image_payload(self):
        resp = self._upload(self.owner_token, data_url='data:text/plain;base64,aGVsbG8=')
        self.assertEqual(resp.status_code, 400)

    def test_upload_rejects_garbage_data_url(self):
        resp = self._upload(self.owner_token, data_url='not-a-data-url-at-all')
        self.assertEqual(resp.status_code, 400)

    def test_uploaded_file_is_servable_by_authenticated_user(self):
        url = self._upload(self.owner_token).get_json()['url']
        resp = self.client.get(url, headers=auth_header(self.owner_token))
        self.assertEqual(resp.status_code, 200)

    def test_serve_upload_rejects_path_traversal_filename(self):
        resp = self.client.get('/uploads/..%2F..%2Fserver%2Fconfig.py', headers=auth_header(self.owner_token))
        self.assertIn(resp.status_code, (404, 400))

    def test_toggle_task_with_photo_url_appears_in_state(self):
        url = self._upload(self.w1_token).get_json()['url']
        resp = self.client.post('/api/tasks/toggle', json={'key': 'A-harvest', 'photoUrl': url}, headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()['photoUrl'], url)
        photos = self.client.get('/api/state', headers=auth_header(self.w1_token)).get_json()['photos']
        self.assertEqual(photos.get('A-harvest'), url)

    def test_undoing_task_clears_its_photo(self):
        url = self._upload(self.w1_token).get_json()['url']
        h = auth_header(self.w1_token)
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest', 'photoUrl': url}, headers=h)
        self.client.post('/api/tasks/toggle', json={'key': 'A-harvest'}, headers=h)
        photos = self.client.get('/api/state', headers=h).get_json()['photos']
        self.assertNotIn('A-harvest', photos)

    def test_toggle_rejects_photo_url_not_matching_our_own_filename_pattern(self):
        resp = self.client.post('/api/tasks/toggle', json={'key': 'A-harvest', 'photoUrl': '/uploads/../../etc/passwd'},
                                 headers=auth_header(self.w1_token))
        self.assertEqual(resp.status_code, 400)


if __name__ == '__main__':
    unittest.main()
