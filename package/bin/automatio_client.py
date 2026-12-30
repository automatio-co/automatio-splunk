"""The two calls of the Automatio API that the add-on needs."""
import time

KEYS = "https://automatio.ai/integrations?tab=api-keys"
REASONS = {
    401: f"The API key is wrong or was deleted. Create one at {KEYS}",
    402: "No credits are left, or the key has reached its limit. See https://automatio.ai/pricing",
    403: f'This key may not run tasks. Tick "Agent runs" for it at {KEYS}',
    404: "No task with this ID belongs to the key.",
    429: "Too many calls in a short time, or the key has reached its limit for today.",
}


class AutomatioError(Exception):
    """Its message is written for the person who set up the alert."""


class Client:
    def __init__(self, send, base_url, api_key, pause=2.0):
        """send(method, url, payload, headers) returns a requests.Response and raises IOError when there is no answer."""
        self._send, self._base_url, self._pause = send, base_url, pause
        self._headers = {"Authorization": f"Bearer {api_key.strip()}", "Accept": "application/json"}

    def start(self, goal, idempotency_key):
        # The idempotency key makes this call safe to repeat: the same key never starts a second task.
        return self._call("POST", "/agent", {"goal": goal, "idempotencyKey": idempotency_key})

    def get(self, task_id):
        return self._call("GET", f"/agent/{task_id}")

    def _call(self, method, path, payload=None, tries=4):
        for attempt in range(1, tries + 1):
            try:
                response = self._send(method, self._base_url + path, payload, self._headers)
            except OSError as error:  # requests.RequestException is an OSError
                if attempt == tries:
                    raise AutomatioError(f"Could not reach Automatio: {type(error).__name__}") from error
                time.sleep(self._pause * attempt)
                continue
            try:
                answer = response.json()
            except ValueError:
                answer = None
            if response.status_code < 300 and isinstance(answer, dict):
                return answer
            if attempt < tries and (response.status_code == 429 or response.status_code >= 500):
                time.sleep(self._pause * attempt)
                continue
            said = answer.get("error") if isinstance(answer, dict) else None
            raise AutomatioError(
                said if isinstance(said, str) and said
                else REASONS.get(response.status_code, f"The call failed on Automatio's side ({response.status_code}). Try again later.")
            )
