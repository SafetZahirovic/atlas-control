#!/usr/bin/env python3
"""Makes xess-games.json from PCGamingWiki's data and our own xess-games-own.json.

Runs once a week on GitHub (.github/workflows/xess-games.yml), so PCGamingWiki gets a few requests a week in all, and none
from the people who use the plugin. Their rules: https://www.pcgamingwiki.com/wiki/PCGamingWiki:API
Needs a bot password that may only query Cargo data, in PCGW_USER and PCGW_PASSWORD.
"""
import datetime
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("PCGW_API", "https://www.pcgamingwiki.com/w/api.php")
CONTACT = os.environ.get("PCGW_CONTACT", "")  # they ask for one
PAUSE = float(os.environ.get("PCGW_PAUSE", 3))  # seconds between requests. They allow 60 a minute
PAGE, PAGES, TITLES, FEWEST = 500, 20, 50, 100
CREDITS = "Includes data from PCGamingWiki (https://www.pcgamingwiki.com), Creative Commons Attribution Non-Commercial Share Alike"


class Wiki:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.opener.addheaders = [("User-Agent", f"atlas-control-xess-list/1.0 ({CONTACT}) Python-urllib")]
        self.asked = False

    def ask(self, post=None, **values):
        if self.asked:
            time.sleep(PAUSE)
        self.asked = True
        url = API + "?" + urllib.parse.urlencode({**values, "format": "json"})
        for last in (False, True):
            try:
                with self.opener.open(url, urllib.parse.urlencode(post).encode() if post else None, timeout=60) as reply:
                    data = json.loads(reply.read(20_000_000))
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or last:
                    raise SystemExit(f"PCGamingWiki answered {e.code}")
                time.sleep(PAUSE * 22)  # blocked for 60 seconds
        if "error" in data:
            raise SystemExit(f"PCGamingWiki: {data['error'].get('code')}: {data['error'].get('info')}")
        return data

    def login(self, user, password):
        token = self.ask(action="query", meta="tokens", type="login")["query"]["tokens"]["logintoken"]
        result = self.ask({"lgname": user, "lgpassword": password, "lgtoken": token}, action="login")["login"]["result"]
        if result != "Success":
            raise SystemExit(f"PCGamingWiki did not accept the login: {result}")

    def games(self):
        """-> {appid: name} of the games on Steam that support XeSS themselves"""
        pages = {}  # number: (name, appids)
        for number in range(PAGES):
            rows = self.ask(action="cargoquery", tables="Game,Video", join_on="Game._pageID=Video._pageID",
                            fields="Game._pageID=ID,Game._pageName=Page,Game.Steam_AppID=Steam,Video.Upscaling=Upscaling",
                            where='Video.Upscaling HOLDS LIKE "%XeSS%"', order_by="Game._pageID", limit=PAGE, offset=number * PAGE)["cargoquery"]
            for row in rows:
                game = row["title"]
                if any(re.match(r"\s*(intel )?xess", kind, re.I) for kind in (game.get("Upscaling") or "").split(",")):
                    appids = [a for a in re.findall(r"\d+", game.get("Steam") or "") if re.fullmatch(r"[1-9]\d{0,9}", a)]
                    if appids:
                        pages[str(game["ID"])] = game["Page"], appids
            if len(rows) < PAGE:
                break
        else:
            raise SystemExit("more pages than expected")
        real = self.built_in(list(pages))
        print("Only through mods, or unclear:", ", ".join(sorted(name for number, (name, _) in pages.items() if number not in real)) or "none")
        return {appid: name for number, (name, appids) in pages.items() if number in real for appid in appids}

    def built_in(self, numbers):
        """The database does not tell games with XeSS from games that get it from a mod ("hackable"). Their pages do."""
        real = set()
        for start in range(0, len(numbers), TITLES):
            more = {}
            for _ in range(TITLES):  # a big answer comes in parts
                answer = self.ask(action="query", prop="revisions", rvprop="content", rvslots="main", formatversion=2,
                                  pageids="|".join(numbers[start:start + TITLES]), **more)
                for page in answer["query"]["pages"]:
                    for revision in page.get("revisions", []):
                        state = re.search(r"^\s*\|\s*upscaling\s*=\s*([a-z ]*)", revision["slots"]["main"]["content"], re.M | re.I)
                        if state and state[1].strip().lower() in ("true", "limited", "always on"):
                            real.add(str(page["pageid"]))
                more = answer.get("continue")
                if not more:
                    break
        return real


def merge(theirs, own):
    """Our own choices win: games we checked are added, and wrong ones left out."""
    games = {**theirs, **own["add"]}
    return {appid: games[appid] for appid in sorted(games, key=int) if appid not in own["remove"]}


def main():
    with open("xess-games-own.json") as f:
        own = json.load(f)
    with open("xess-games.json") as f:
        before = json.load(f)
    wiki = Wiki()
    wiki.login(os.environ["PCGW_USER"], os.environ["PCGW_PASSWORD"])
    theirs = wiki.games()
    count = len(set(theirs.values()))
    if count < FEWEST:
        raise SystemExit(f"only {count} games, that can't be right")
    games = merge(theirs, own)
    old = before["games"]
    if len(games) < len(old) * .8:
        raise SystemExit(f"{len(games)} games instead of {len(old)}, that can't be right")
    print(f"{count} games from PCGamingWiki, {len(set(games.values()))} in all. Steam numbers with DLC and editions: {len(games)}, "
          f"{len(games.keys() - old.keys())} new, {len(old.keys() - games.keys())} gone")
    if games == old:
        return
    with open("xess-games.json", "w") as f:
        json.dump({"updated": datetime.date.today().isoformat(), "credits": CREDITS, "games": games}, f, indent=2, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
