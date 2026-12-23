"""Which Steam games support XeSS: our own list, and games that were found on this device."""
import json
import os
import re
import threading
import time

URL = "https://raw.githubusercontent.com/SafetZahirovic/atlas-control/main/xess-games.json"
BUNDLED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xess-games.json")
CHECK_EVERY = 7 * 24 * 3600


def parse(text):
    """-> {"updated": day, "games": {appid: name}}; refuses anything that does not look like our list."""
    data = json.loads(text)
    games = data["games"]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", data["updated"]) or not isinstance(games, dict) or not 20 <= len(games) <= 20000:
        raise ValueError("unexpected list of games")
    if not all(re.fullmatch(r"[1-9]\d{0,9}", appid) and isinstance(name, str) for appid, name in games.items()):
        raise ValueError("unexpected game in the list")
    return {"updated": data["updated"], "games": games}


class XessGames:
    def __init__(self, folder):
        self.path, self.lock = os.path.join(folder, "xess-games.json"), threading.Lock()
        with open(BUNDLED) as f:
            self.list = parse(f.read())
        self.checked, self.found = 0, set()
        try:
            with open(self.path) as f:
                saved = json.load(f)
            self.found = {int(a) for a in saved["found"]}
            self.checked = float(saved["checked"])
            self._use(saved["list"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def _use(self, new):
        """The newest list wins, whether it came with the plugin or was downloaded."""
        new = parse(json.dumps(new))
        if new["updated"] >= self.list["updated"]:
            self.list = new

    def _save(self):
        with open(self.path + ".new", "w") as f:
            json.dump({"checked": self.checked, "found": sorted(self.found), "list": self.list}, f)
        os.replace(self.path + ".new", self.path)

    def known(self):
        return sorted({int(a) for a in self.list["games"]} | self.found)

    def due(self):
        return not 0 <= time.time() - self.checked < CHECK_EVERY

    def update(self, fetch):
        """-> did anything change?"""
        text = fetch(URL)
        with self.lock:
            before = self.known()
            self._use(json.loads(text))
            self.checked = time.time()
            self._save()
            return self.known() != before

    def remember(self, appids):
        """Games with XeSS files of their own; still known after they are removed. -> did anything change?"""
        with self.lock:
            new = {int(a) for a in appids} - set(self.known())
            if new:
                self.found |= new
                self._save()
            return bool(new)
