import json
from http.client import HTTPConnection
import io
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from mtb.catalog import ALIPAY, records
from mtb.server import Choice, create_server, serve_choice


class AgentReviewTest(unittest.TestCase):
    def setUp(self):
        self.task = '查我上次买的水。Keep this verbatim.'
        self.proposed = ['phoneworld/mjd', 'appsim/jd']
        self.review = Choice(self.task, self.proposed[:1], self.proposed[1:])
        self.body = {'apps': self.proposed[:1], 'fingerprints': {self.proposed[0]: records()[self.proposed[0]]['fingerprint']}}

    def test_constraints(self):
        with self.assertRaisesRegex(ValueError, 'Supply'):
            Choice('test', [], [])
        with self.assertRaisesRegex(ValueError, 'task'):
            Choice('', [ALIPAY], [])
        for altered in ({'apps': []}, {'apps': [ALIPAY]}, {'task': 'Different'}, {'locked': False},
                        {'fingerprints': {}}, {'judge': '/tmp/fake'}, {'focus': ALIPAY}, {'cancel': 1}):
            with self.assertRaises(ValueError):
                self.review.submit(dict(self.body, **altered))
        self.assertEqual(self.review.submit({'cancel': True}), {'cancelled': True})
        self.assertEqual(self.review.submit(self.body)['task'], self.task)

    def test_notes_only_belong_to_review(self):
        key = self.proposed[0]
        note = 'Look at the previous order before choosing. <hello>'
        review = Choice(self.task, [key], [], [(key, note)])
        self.assertEqual(review.notes, {key: note})
        self.assertNotIn('notes', review.submit(self.body))
        for invalid in [[(key, '')], [(key, 'x' * 601)], [(key, 'a'), (key, 'b')], [(ALIPAY, note)]]:
            with self.assertRaises(ValueError):
                Choice(self.task, [key], [], invalid)

    def test_private_and_one_response(self):
        with create_server(0, self.task, self.proposed[:1]) as listener:
            listener.review = self.review
            t = threading.Thread(target=listener.serve_forever, args=(.05,), daemon=True)
            t.start()

            def request(route, status, body=None, token=None):
                headers = {'Content-Type': 'application/json', 'X-MTB': '1'}
                if token is not None:
                    headers['X-MTB-Review'] = token
                c = HTTPConnection(*listener.server_address, timeout=5)
                try:
                    c.request('GET' if body is None else 'POST', route,
                              json.dumps(body) if body is not None else None, headers=headers)
                    res = c.getresponse()
                    self.assertEqual(res.status, status)
                    return json.loads(res.read())
                finally:
                    c.close()

            try:
                self.assertNotIn('initial', request('/api/catalog', 403))
                request('/api/catalog', 403, token='wrong')
                request('/api/choose', 403, self.body)
                token = self.review.token
                reply = request('/api/catalog', 200, token=token)
                self.assertEqual(reply['candidates'], self.proposed)
                self.assertEqual(reply['initial']['task'], self.task)
                self.assertNotIn('samples', reply)
                request('/api/sample', 404, self.body, token)
                request('/api/export', 404, self.body, token)
                request('/api/choose', 400, dict(self.body, task='other'), token)
                self.assertFalse(self.review.done.is_set())
                self.assertTrue(request('/api/choose', 200, self.body, token)['received'])
                self.assertTrue(self.review.done.wait(2))
                self.assertTrue(self.review.result['locked'])
                self.assertEqual(self.review.result['apps'], self.proposed[:1])
                request('/api/choose', 409, {'cancel': True}, token)
                self.assertNotIn('cancelled', self.review.result)
            finally:
                listener.shutdown()
                t.join()

    def test_cli_choice_and_cancel(self):
        for cancel in (False, True):
            p = subprocess.Popen([sys.executable, '-B', '-m', 'mtb', 'choose', '--task', self.task, '--app',
                                  self.proposed[0], '--candidate', self.proposed[1], '--no-open', '--timeout', '12'],
                                 cwd=Path(__file__).resolve().parents[1], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, encoding='utf-8')
            try:
                url = urlsplit(p.stderr.readline().strip())
                self.assertEqual(url.hostname, '127.0.0.1')
                self.assertNotIn(self.task, url.geturl())
                body = {'cancel': True} if cancel else self.body
                c = HTTPConnection(url.hostname, url.port, timeout=4)
                try:
                    c.request('POST', '/api/choose', json.dumps(body), headers={
                        'Content-Type': 'application/json', 'X-MTB': '1',
                        'X-MTB-Review': url.fragment.removeprefix('review=')})
                    response = c.getresponse()
                    self.assertEqual(response.status, 200)
                    response.read()
                finally:
                    c.close()
                output, error = p.communicate(timeout=5)
                self.assertEqual(p.returncode, 3 if cancel else 0, error)
                selected = json.loads(output)
                self.assertEqual(selected, self.review.submit(body))
            finally:
                if p.poll() is None:
                    p.terminate()
                    p.communicate(timeout=4)

    def test_timeout_is_not_approval(self):
        with patch('sys.stderr', new=io.StringIO()), self.assertRaisesRegex(RuntimeError, 'timed out'):
            serve_choice(0, False, self.task, self.proposed, [], timeout=.01)
