"""python3 -m unittest: the parts that need no Splunk."""
import csv
import gzip
import os
import sys
import tempfile
import types
import unittest

for name in ("import_declare_test", "solnlib", "solnlib.conf_manager", "splunklib", "splunklib.client", "splunklib.binding"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["solnlib"].conf_manager = sys.modules["solnlib.conf_manager"]
sys.modules["splunklib"].client = sys.modules["splunklib.client"]
sys.modules["splunklib.binding"].HTTPError = type("HTTPError", (Exception,), {})
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "package", "bin"))

from automatio_client import AutomatioError, Client  # noqa: E402
from automatio_task_helper import note, whole_number, with_rows  # noqa: E402


class Answer:
    def __init__(self, status, body):
        self.status_code, self.body = status, body

    def json(self):
        if self.body is None:
            raise ValueError
        return self.body


def client(*answers):
    calls = []

    def send(method, url, payload, headers):
        calls.append((method, url, payload, headers))
        answer = answers[min(len(calls), len(answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return Client(send, "https://api.test", " key ", pause=0), calls


class Calls(unittest.TestCase):
    def test_a_start_is_repeated_with_the_same_key(self):
        api, calls = client(ConnectionError(), Answer(502, None), Answer(202, {"jobId": "t", "status": "running"}))
        self.assertEqual(api.start("Look", "k1")["jobId"], "t")
        self.assertEqual([call[2]["idempotencyKey"] for call in calls], ["k1"] * 3)
        self.assertEqual(calls[0][3]["Authorization"], "Bearer key")

    def test_a_refusal_says_why(self):
        for answer, words in ((Answer(401, {}), "The API key is wrong"), (Answer(402, {"error": "No credits left."}), "No credits left."),
                              (Answer(500, None), "(500)"), (Answer(200, None), "(200)"), (ConnectionError("https://secret"), "Could not reach Automatio: ConnectionError")):
            with self.assertRaises(AutomatioError) as caught:
                client(answer)[0].get("t")
            self.assertIn(words, str(caught.exception))


class Settings(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(whole_number("", "Rows", 0, 50, 7), 7)
        self.assertEqual(whole_number(" 50 ", "Rows", 0, 50, 7), 50)
        for wrong in ("51", "-1", "1.5", "all"):
            with self.assertRaises(AutomatioError):
                whole_number(wrong, "Rows", 0, 50, 7)

    def test_rows_are_sent_only_when_asked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "results.csv.gz")
            with gzip.open(path, "wt", encoding="utf-8", newline="") as file:
                lines = csv.writer(file)
                lines.writerow(["host", "error", "__mv_host"])
                lines.writerows([["web-1", 'disk "full" ü', "x"], ["web-2", "", ""], ["web-3", "z", ""]])
            self.assertEqual(with_rows("Look", path, 0), "Look")
            text = with_rows("Look", path, 2)
            self.assertTrue(text.startswith("Look\n\n"))
            self.assertTrue(text.endswith('[{"host": "web-1", "error": "disk \\"full\\" ü"}, {"host": "web-2"}]'))
        self.assertEqual(with_rows("Look", "/no/such/file", 5), "Look")

    def test_notes(self):
        self.assertEqual(note({"jobId": "t", "status": "completed"}), "")
        self.assertIn("question", note({"jobId": "t", "status": "awaiting_input"}))
        self.assertIn("ended as failed", note({"jobId": "t", "status": "failed"}))
        self.assertIn("in Automatio only", note({"jobId": "t", "status": "completed", "resultWithheld": True}))
        self.assertIn("ended early (budget)", note({"jobId": "t", "status": "completed", "stoppedEarly": "budget"}))


if __name__ == "__main__":
    unittest.main()
