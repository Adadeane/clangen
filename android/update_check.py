"""Build46: in-app update check against Adam's GitHub fork releases.

Boot thread queries Adadeane/clangen latest release, compares tag
build<N> with CURRENT_BUILD. StartScreen polls get_update() and shows
the prompt; tapping opens the APK asset URL (Android downloads and
prompts install). Silent on any failure (offline etc).
"""
import json
import os
import threading
import urllib.request

CURRENT_BUILD = 46
_REPO = "Adadeane/clangen"
_state = {"checked": False, "available": False, "build": None, "url": None}
_lock = threading.Lock()


def _check():
    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{_REPO}/releases/latest",
            headers={"Accept": "application/vnd.github+json",
                     "User-Agent": "ClanGen-Android"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        tag = str(data.get("tag_name", ""))
        build = int(tag.lower().replace("build", "").strip("v. "))
        url = None
        for asset in data.get("assets", []):
            if str(asset.get("name", "")).endswith(".apk"):
                url = asset.get("browser_download_url")
                break
        if url is None:
            url = data.get("html_url")
        with _lock:
            _state.update(checked=True, build=build, url=url,
                          available=bool(build > CURRENT_BUILD and url))
    except Exception:
        with _lock:
            _state.update(checked=True, available=False)


def start_update_check():
    if os.environ.get("ANDROID_PRIVATE"):
        threading.Thread(target=_check, daemon=True).start()


def get_update():
    with _lock:
        return dict(_state)


def open_update():
    url = get_update().get("url")
    if not url:
        return
    try:
        from scripts.housekeeping.datadir import open_url
        open_url(url)
    except Exception:
        pass
