from __future__ import annotations

import json
import socket
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fuse.server import make_handler


SCENARIO = {
    "machines": [{"id": "M1", "name": "Cutting", "power_kw": 2}],
    "jobs": [{"id": "J1", "due_time": 3, "operations": [{"id": "cut", "processing_times": {"M1": 1}}]}],
}


class DashboardServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get(self, path):
        with urlopen(self.base + path, timeout=3) as response:
            return response.status, response.headers, response.read()

    def post(self, path, payload):
        request = Request(self.base + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read())

    def test_health_endpoint(self):
        status, _, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

    def test_health_has_security_headers(self):
        _, headers, _ = self.get("/api/health")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertIn("Content-Security-Policy", headers)

    def test_dashboard_document_is_served(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        self.assertIn(b"Production", body)

    def test_stylesheet_is_served(self):
        status, headers, body = self.get("/app.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", headers.get("Content-Type", ""))
        self.assertTrue(body)

    def test_javascript_is_served(self):
        status, headers, body = self.get("/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers.get("Content-Type", ""))
        self.assertIn(b"/api/simulate", body)

    def test_example_scenario_is_available(self):
        status, _, example = self.get("/api/example")
        self.assertEqual(status, 200)
        self.assertIn("machines", json.loads(example))

    def test_validate_scenario(self):
        status, result = self.post("/api/validate", {"scenario": SCENARIO})
        self.assertEqual(status, 200)
        self.assertTrue(result["valid"])
        self.assertEqual(result["jobs"], 1)

    def test_simulate_endpoint(self):
        status, result = self.post("/api/simulate", {"scenario": SCENARIO, "policy": "spt"})
        self.assertEqual(status, 200)
        self.assertEqual(result["summary"]["jobs_completed"], 1)

    def test_optimizer_endpoint(self):
        status, result = self.post("/api/optimize", {"scenario": SCENARIO, "objective": "makespan"})
        self.assertEqual(status, 200)
        self.assertIn(result["best_policy"], {"fifo", "spt", "edd", "critical_ratio"})

    def test_pareto_endpoint_returns_frontier(self):
        status, result = self.post("/api/pareto", {"scenario": SCENARIO})
        self.assertEqual(status, 200)
        self.assertEqual(result["candidate_count"], 4)
        self.assertGreaterEqual(result["frontier_count"], 1)

    def test_verify_endpoint_accepts_a_valid_schedule(self):
        from fuse.models import FactoryConfig
        from fuse.simulator import simulate

        scenario = SCENARIO
        result = simulate(FactoryConfig.from_dict(scenario), "spt")
        status, report = self.post("/api/verify", {"scenario": scenario, "result": result})
        self.assertEqual(status, 200)
        self.assertTrue(report["valid"], report["violations"])

    def test_bad_configuration_is_rejected(self):
        with self.assertRaises(HTTPError) as error:
            self.post("/api/simulate", {"scenario": {"machines": [], "jobs": []}, "policy": "spt"})
        self.assertEqual(error.exception.code, 400)

    def test_unknown_endpoint_is_not_found(self):
        with self.assertRaises(HTTPError) as error:
            self.get("/missing-endpoint")
        self.assertEqual(error.exception.code, 404)

    def test_oversized_request_is_rejected_before_body_read(self):
        content_length = 2 * 1024 * 1024 + 1
        request = (
            "POST /api/validate HTTP/1.1\r\n"
            "Host: 127.0.0.1\r\n"
            f"Content-Length: {content_length}\r\n"
            "Content-Type: application/json\r\n"
            "Connection: close\r\n\r\n"
        ).encode("ascii")
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=3) as connection:
            connection.sendall(request)
            response = bytearray()
            while b"\r\n\r\n" not in response:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                response.extend(chunk)
        status_line = bytes(response).split(b"\r\n", 1)[0]
        self.assertIn(b" 413 ", status_line)


if __name__ == "__main__":
    unittest.main()
