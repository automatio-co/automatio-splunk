"""Uses the add-on in a real Splunk through its REST API, with a stand-in for the service: python3 tests/in_splunk.py"""
import base64
import json
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SPLUNK, PASSWORD, APP = "https://localhost:8089", "Test-pass-1", "/servicesNS/nobody/TA_automatio"
seen, looks = [], {}


class Service(BaseHTTPRequestHandler):
    def answer(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_call(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        body = json.loads(body) if body else None
        path = urllib.parse.urlparse(self.path).path  # a proxy request carries the whole address
        seen.append({"call": f"{self.command} {path}", "body": body, "proxied": self.path.startswith("http")})
        if self.headers.get("Authorization") != "Bearer test-key":
            return self.answer(401, {})
        if self.command == "POST":
            return self.answer(202, {"jobId": f"task-{len(seen)}", "status": "running"})
        looks[path] = looks.get(path, 0) + 1
        if looks[path] < 3:
            return self.answer(200, {"status": "running", "result": None})
        return self.answer(200, {"status": "completed", "result": 'The disk of "web-1" is full. ü\nSecond line.', "creditsSpent": 42})

    do_GET = do_POST = handle_call

    def log_message(self, *args):
        pass


threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 9900), Service).serve_forever, daemon=True).start()
insecure = ssl._create_unverified_context()  # the test Splunk has a certificate of its own


def call(path, user="admin", method=None, **fields):
    data = urllib.parse.urlencode(fields).encode() if fields else None
    request = urllib.request.Request(f"{SPLUNK}{path}{'&' if '?' in path else '?'}output_mode=json", data=data, method=method)
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{user}:{PASSWORD}".encode()).decode())
    try:
        with urllib.request.urlopen(request, context=insecure, timeout=200) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{path}: {error.code} {error.read().decode()[:600]}") from error


def search(spl, user="admin"):
    result = call("/servicesNS/nobody/TA_automatio/search/jobs", user=user, search=spl, exec_mode="oneshot", count="0")
    print(spl[:110], "->", json.dumps(result.get("messages", []))[:700])
    return result.get("results", [])


def tasks(**wanted):
    rows = search("| inputlookup automatio_tasks | sort started")
    return [row for row in rows if all(row.get(name) == value for name, value in wanted.items())]


call(f"{APP}/TA_automatio_account", name="main", api_key="test-key")
call(f"{APP}/TA_automatio_account", name="wrong", api_key="old-key")
assert "test-key" not in json.dumps(call(f"{APP}/TA_automatio_account/main")), "the key is not shown again"

rows = '| makeresults count=3 | streamstats count as n | eval host="web-".n, error="disk \\"full\\" ü" | table host error '
send = "| sendalert automatio_task param.account={} param.task=\"{}\" param.rows={} param.wait_minutes={}"
search(rows + send.format("main", "Find out why $result.host$ reports this", 2, 1))
[done] = tasks()
print(done)
assert done["status"] == "completed" and done["credits_spent"] == "42", done
assert done["answer"] == 'The disk of "web-1" is full. ü\nSecond line.'
assert done["task"] == "Find out why web-1 reports this"
assert done["link"] == "https://automatio.ai/chat/" + done["task_id"]
goal = seen[0]["body"]["goal"]
assert goal.startswith("Find out why web-1 reports this\n\n") and goal.count('"host"') == 2 and "ü" in goal, goal

search(rows + send.format("wrong", "x", 0, 1))
assert "The API key is wrong" in tasks(status="failed")[0]["note"]
search(rows + send.format("nobody", "x", 0, 1))
assert 'There is no account "nobody"' in tasks(status="failed")[1]["note"]
search(rows + send.format("main", "y", 99, 1))
assert "from 0 to 50" in tasks(status="failed")[2]["note"]

# People who are not administrators own most alerts.
for role in ("power", "user"):
    call("/services/authentication/users", name=f"some_{role}", password=PASSWORD, roles=role)
    try:
        search(rows + send.format("main", f"Asked by a {role}", 0, 1), user=f"some_{role}")
    except SystemExit as error:
        print(error)
    print(role, [(row["status"], row.get("note")) for row in tasks(task=f"Asked by a {role}")])

# A scheduled alert, the way people use it.
call(f"{APP}/saved/searches", name="Disk full", search=rows, is_scheduled="1", cron_schedule="* * * * *", alert_type="number of events",
     alert_comparator="greater than", alert_threshold="0", actions="automatio_task", **{
         "alert.track": "1", "dispatch.earliest_time": "-5m", "dispatch.latest_time": "now", "action.automatio_task.param.account": "main",
         "action.automatio_task.param.task": "$name$: look at $result.host$", "action.automatio_task.param.rows": "0"})
for _ in range(40):
    time.sleep(5)
    fired = tasks(alert="Disk full", status="completed")
    if fired:
        break
assert fired and fired[0]["task"] == "Disk full: look at web-1", fired
call(f"{APP}/saved/searches/Disk%20full", is_scheduled="0")

assert not any(one["proxied"] for one in seen)
call(f"{APP}/TA_automatio_settings/proxy", proxy_enabled="1", proxy_type="http", proxy_url="host.docker.internal", proxy_port="9900")
search(rows + send.format("main", "Through the proxy", 0, 1))
assert tasks(task="Through the proxy")[0]["status"] == "completed" and seen[-1]["proxied"], "the proxy is used"
print("all steps passed")
