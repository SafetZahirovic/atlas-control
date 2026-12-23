"""Feedback as an issue on GitHub, under the tester's own account.

GitHub shows a code, the tester enters it on a phone, and this gets a key that can only do one thing: issues in our repository.
The key stays in memory until the issue is made. It is never written down, logged or shown to the panel.
"""
import json
import pwd
import re
import subprocess
import threading
import time

REPO = "SafetZahirovic/atlas-control"
CLIENT_ID = "Iv23lir6h6j2lJCgXmEf"  # of the GitHub app; not a secret
CODE_URL, KEY_URL = "https://github.com/login/device/code", "https://github.com/login/oauth/access_token"
ISSUES = f"https://api.github.com/repos/{REPO}/issues"
PAGE = "https://github.com/login/device"
KINDS = {"problem": "Problem", "idea": "Idea"}
LONGEST_TEXT, LONGEST_BODY = 4000, 60000  # GitHub takes 65536 characters
PROBLEMS = {
    "access_denied": "it was cancelled on GitHub", "expired_token": "the code ran out. Try again",
    "installation_missing_access": "the GitHub app is not installed on the plugin's repository",
    "device_flow_disabled": "signing in is not set up on GitHub", "incorrect_client_credentials": "signing in is not set up on GitHub",
}


def hiccup(status, answer):
    """GitHub sometimes says "try again". Fine for signing in; never used for the issue itself, which could then be there twice."""
    return status >= 500 or answer.get("error") == "request_failed"


def text(value, longest=LONGEST_TEXT):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(value or "")).strip()[:longest]


def compose(answers, report, version, system, clean):
    """-> (title, body) as they will be seen on GitHub. answers: kind, part, what, expected, when, often, game"""
    kind = answers.get("kind")
    if kind not in KINDS:
        raise ValueError("choose a problem or an idea")
    what = clean(text(answers.get("what")))
    if len(what) < 5:
        raise ValueError("write a few words first")
    part = text(answers.get("part"), 60) or "Other"
    first = re.split(r"[\n.!?]", what)[0].strip() or what
    title = f"[{KINDS[kind]}] {part}: {first if len(first) <= 80 else first[:77].rstrip() + '...'}"
    lines = [what, "", f"- Part: {part}", f"- Atlas Control {version}, {system}"]
    if kind == "problem":
        lines[2:2] = ["**Expected:** " + (clean(text(answers.get("expected"))) or "not filled in"), ""]
        lines += [f"- {label}: {text(answers.get(key), 100) or 'not filled in'}" for key, label in (("when", "When"), ("often", "How often"), ("game", "Game"))]
        head = "\n".join(lines) + "\n\n<details><summary>Report</summary>\n\n~~~~text\n"
        end = "\n~~~~\n\n</details>\n"
        report = report.replace("~~~~", "~ ~ ~")
        room = LONGEST_BODY - len(head) - len(end)
        if len(report) > room:
            report = report[:room - 20].rstrip() + "\n(cut off)"
        return title, head + report + end
    return title, "\n".join(lines) + "\n"


def quoted(value):
    """For a curl config file."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t") + '"'


class Feedback:
    def __init__(self, user):
        self.user, self.lock, self.run = user, threading.Lock(), 0
        self.state = {"step": "idle"}

    def post(self, url, data, key=None):
        """-> (status, answer). Everything goes through stdin: a command line can be read by other programs."""
        headers = ["Accept: application/json", "Content-Type: application/json"] + ([f"Authorization: Bearer {key}", "X-GitHub-Api-Version: 2022-11-28"] if key else [])
        config = "\n".join([f"url = {quoted(url)}", *(f"header = {quoted(h)}" for h in headers), f"data-raw = {quoted(json.dumps(data))}"]) + "\n"
        done = subprocess.run(["runuser", "-u", self.user, "--", "curl", "-sS", "--proto", "=https", "--max-time", "30", "--max-filesize", "2000000", "-A", "atlas-control",
                               "-w", "\n%{http_code}", "-K", "-"], input=config.encode(), capture_output=True, timeout=45, cwd="/",
                              env={"HOME": pwd.getpwnam(self.user).pw_dir, "USER": self.user, "LANG": "C.UTF-8", "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"})
        if done.returncode:
            raise RuntimeError("could not reach GitHub")
        body, _, status = done.stdout.decode(errors="replace").rpartition("\n")
        try:
            answer = json.loads(body)
        except ValueError:
            answer = {}
        return int(status or 0), answer if isinstance(answer, dict) else {}

    def start(self, title, body, sleep=time.sleep):
        """Asks GitHub for a code. -> the state for the panel; the rest happens in wait()."""
        if not CLIENT_ID:
            raise RuntimeError("sending is not set up in this version. Save a file instead")
        with self.lock:
            self.run += 1
            run = self.run
        for pause in (2, 4, 0):
            status, answer = self.post(CODE_URL, {"client_id": CLIENT_ID})
            if not pause or not hiccup(status, answer):
                break
            sleep(pause)
        code, device = answer.get("user_code"), answer.get("device_code")
        if status != 200 or not isinstance(device, str) or not re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", str(code)):
            raise RuntimeError(PROBLEMS.get(answer.get("error"), f"GitHub gave no code ({status})"))
        life, pause = min(1800, int(answer.get("expires_in", 900))), min(60, max(5, int(answer.get("interval", 5))))
        with self.lock:
            if run != self.run:
                raise RuntimeError("cancelled")
            self.state = {"step": "code", "code": code, "page": PAGE, "until": time.time() + life}
        return run, (device, life, pause, title, body)

    def cancel(self):
        with self.lock:
            if self.state["step"] != "sending":  # too late to stop
                self.run += 1
                self.state = {"step": "idle"}

    def tell(self, run, **state):
        with self.lock:
            if run != self.run:
                return False
            self.state = state
            return True

    def wait(self, run, job, sleep=time.sleep):
        try:
            self._wait(run, *job, sleep)
        except Exception as e:
            self.tell(run, step="failed", error=str(e) or type(e).__name__)

    def _wait(self, run, device, life, pause, title, body, sleep):
        end, misses = time.monotonic() + life, 0
        while True:
            for _ in range(pause):
                sleep(1)
                if run != self.run:
                    return
            if time.monotonic() > end:
                raise RuntimeError(PROBLEMS["expired_token"])
            try:
                status, answer = self.post(KEY_URL, {"client_id": CLIENT_ID, "device_code": device,
                                                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
                if hiccup(status, answer):
                    raise RuntimeError(f"GitHub has a problem ({status}). Try again later")
                misses = 0
            except RuntimeError:  # the network can be away for a moment
                misses += 1
                if misses > 5:
                    raise
                continue
            key, error = answer.get("access_token"), answer.get("error")
            if key:
                break
            if error == "slow_down":
                pause = min(60, max(pause + 5, int(answer.get("interval") or 0)))
            elif error != "authorization_pending":
                raise RuntimeError(PROBLEMS.get(error, f"signing in did not work ({error or 'no answer'})"))
        if not self.tell(run, step="sending"):
            return
        status, answer = self.post(ISSUES, {"title": title, "body": body}, key)
        number, url = answer.get("number"), answer.get("html_url")
        if status != 201 or not isinstance(number, int):
            raise RuntimeError({403: "GitHub did not allow it. The GitHub app may not be installed on the plugin's repository", 404: "GitHub did not allow it. The GitHub app may not be installed on the plugin's repository", 410: "issues are turned off"}.get(status, "GitHub did not accept it") + f" ({status}: {text(answer.get('message'), 100)})")
        self.tell(run, step="sent", number=number, url=url if str(url).startswith(f"https://github.com/{REPO}/issues/") else f"https://github.com/{REPO}/issues/{number}")
