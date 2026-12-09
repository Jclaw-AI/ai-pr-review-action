"""Runs main() end to end against a local fake of the GitHub API and a model API."""
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import review  # noqa: E402

from test_review import DIFF  # noqa: E402

ANSWER = {
    "findings": [
        {"path": ".github/app.py", "start_line": 2, "end_line": 3, "priority": 0, "title": "Crash", "body": "Fix it."},
        {"path": ".github/app.py", "start_line": 90, "end_line": 90, "priority": 1, "title": "Elsewhere", "body": "Off diff."},
    ],
    "summary": "Risky change.",
}


class Fake(BaseHTTPRequestHandler):
    state: dict = {}

    def log_message(self, *args):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/repos/o/r/pulls/7/reviews"):
            return self.send(200, self.state["reviews"])
        if self.path == "/repos/o/r/pulls/7":
            assert self.headers["Accept"] == "application/vnd.github.v3.diff"
            return self.send(200, DIFF.encode(), "text/plain")
        self.send(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/chat/completions":
            assert self.headers["Authorization"] == "Bearer sk-test"
            self.state["model_calls"] += 1
            if "response_format" in body and self.state.get("no_json_mode"):
                return self.send(400, {"error": {"message": "response_format is not supported"}})
            return self.send(200, {"choices": [{"message": {"content": json.dumps(ANSWER)}}]})
        if self.path == "/repos/o/r/pulls/7/reviews":
            if body["comments"] and self.state.get("reject_lines"):
                return self.send(422, {"message": "Unprocessable Entity"})
            self.state["reviews"].append(body)
            return self.send(200, {"id": 1})
        self.send(404, {})


class EndToEnd(unittest.TestCase):
    def setUp(self):
        Fake.state = {"reviews": [], "model_calls": 0}
        self.server = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{self.server.server_port}"
        event = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        self.event = {"pull_request": {
            "number": 7, "title": "t", "body": "b",
            "head": {"sha": "abc1234", "repo": {"full_name": "o/r"}},
            "base": {"repo": {"full_name": "o/r"}},
        }}
        json.dump(self.event, event)
        event.close()
        self.env = {
            "GITHUB_EVENT_PATH": event.name, "GITHUB_REPOSITORY": "o/r",
            "INPUT_API_KEY": "sk-test", "INPUT_MODEL": "m", "INPUT_BASE_URL": url + "/v1",
            "INPUT_GITHUB_TOKEN": "gh-test", "INPUT_LANGUAGE": "en", "INPUT_FAIL_ON_P0": "true",
        }
        self.old_env = dict(os.environ)
        os.environ.update(self.env)
        review.GITHUB_API = url
        self.event_path = event.name

    def write_event(self):
        with open(self.event_path, "w", encoding="utf-8") as f:
            json.dump(self.event, f)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        os.unlink(self.event_path)
        os.environ.clear()
        os.environ.update(self.old_env)

    def test_review_is_published_once(self):
        self.assertEqual(review.main(), 1)  # P0 found and fail-on-p0 is on
        posted = Fake.state["reviews"][0]
        self.assertEqual(posted["commit_id"], "abc1234")
        self.assertEqual(posted["event"], "COMMENT")
        self.assertEqual(posted["comments"][0]["path"], ".github/app.py")
        self.assertEqual((posted["comments"][0]["start_line"], posted["comments"][0]["line"]), (2, 3))
        self.assertIn("Elsewhere", posted["body"])  # off-diff finding moved into the body
        self.assertIn("<!-- ai-pr-review head:abc1234 -->", posted["body"])

        # Same head commit again: no second model call, no second review,
        # and the job keeps failing because the earlier review found a P0.
        self.assertEqual(review.main(), 1)
        self.assertEqual(Fake.state["model_calls"], 1)
        self.assertEqual(len(Fake.state["reviews"]), 1)

        os.environ["INPUT_FAIL_ON_P0"] = "false"
        self.assertEqual(review.main(), 0)
        self.assertEqual(len(Fake.state["reviews"]), 1)

    def test_fork_is_skipped(self):
        self.event["pull_request"]["head"]["repo"] = {"full_name": "someone/r"}
        self.write_event()
        self.assertEqual(review.main(), 0)
        self.assertEqual((Fake.state["model_calls"], Fake.state["reviews"]), (0, []))

    def test_rejected_line_moves_findings_into_body(self):
        Fake.state["reject_lines"] = True
        self.assertEqual(review.main(), 1)
        posted = Fake.state["reviews"][0]
        self.assertEqual(posted["comments"], [])
        self.assertIn("Crash", posted["body"])
        self.assertIn("Elsewhere", posted["body"])
        self.assertIn("<!-- ai-pr-review head:abc1234 -->", posted["body"])

    def test_json_mode_fallback(self):
        Fake.state["no_json_mode"] = True
        self.assertEqual(review.main(), 1)
        self.assertEqual(Fake.state["model_calls"], 2)
        self.assertEqual(len(Fake.state["reviews"]), 1)

    def test_no_api_key_skips(self):
        os.environ["INPUT_API_KEY"] = ""
        self.assertEqual(review.main(), 0)
        self.assertEqual(Fake.state["reviews"], [])


if __name__ == "__main__":
    unittest.main()
