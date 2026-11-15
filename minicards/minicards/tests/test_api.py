import json
import threading
import unittest
import urllib.error
import urllib.request

from minicards.app import create_server


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, method, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"null")

    def test_full_study_flow_with_undo(self):
        status, deck = self.call("POST", "/api/decks", {"name": "Fluxo completo"})
        self.assertEqual(status, 201)
        status, card = self.call("POST", f"/api/decks/{deck['id']}/cards",
                                 {"front": "Camadas", "back": "Só chamam as de baixo"})
        self.assertEqual(status, 201)
        _, due = self.call("GET", f"/api/decks/{deck['id']}/due")
        self.assertEqual([c["id"] for c in due], [card["id"]])
        status, reviewed = self.call("POST", f"/api/cards/{card['id']}/review", {"grade": "good"})
        self.assertEqual((status, reviewed["interval_days"]), (200, 1))
        _, due = self.call("GET", f"/api/decks/{deck['id']}/due")
        self.assertEqual(due, [])
        status, restored = self.call("POST", "/api/undo", {})
        self.assertEqual((status, restored["repetitions"]), (200, 0))

    def test_errors_use_proper_status_codes(self):
        self.assertEqual(self.call("GET", "/api/decks/999/cards")[0], 404)
        self.assertEqual(self.call("POST", "/api/decks", {"name": ""})[0], 400)
        self.assertEqual(self.call("GET", "/api/nada")[0], 404)
        self.assertEqual(self.call("POST", "/api/cards/1/review", {"grade": "x"})[0], 404)

    def test_invalid_json_is_a_400(self):
        req = urllib.request.Request(self.base + "/api/decks", data=b"{nao e json", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)

    def test_foreign_origin_is_refused_but_localhost_is_allowed(self):
        status, _ = self.call("POST", "/api/decks", {"name": "Origem externa"},
                              headers={"Origin": "https://site-malicioso.example"})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/decks", {"name": "Origem local"},
                              headers={"Origin": "http://localhost:8000"})
        self.assertEqual(status, 201)

    def test_static_files_come_from_a_fixed_list(self):
        with urllib.request.urlopen(self.base + "/") as resp:
            self.assertIn(b"MiniCards", resp.read())
            self.assertEqual(resp.headers["X-Content-Type-Options"], "nosniff")
        for path in ("/../api/server.py", "/%2e%2e/api/server.py", "/app.py"):
            self.assertEqual(self.call("GET", path)[0], 404)


if __name__ == "__main__":
    unittest.main()
