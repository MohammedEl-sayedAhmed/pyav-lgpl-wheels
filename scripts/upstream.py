"""What upstream.json pins, and a download that is checked against it. Standard library only.

    python scripts/upstream.py        prints version=, tag=, recipe=, copy= and container=, as the workflow's outputs
                                      take them. It stops when reminder/requirements.txt, which Dependabot raises, has
                                      another PyAV
"""
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINS = json.loads((ROOT / "upstream.json").read_text(encoding="utf-8"))
VERSION = f"{PINS['pyav']['version']}+{PINS['pyav']['suffix']}"
TAG = f"{PINS['pyav']['version']}-{PINS['build']}"


def download(url, path, sha256):
    """The file at url, saved as path. A file with another SHA-256 stops the build and isn't kept."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        data = path.read_bytes()
    else:
        for left in (2, 1, 0):  # three tries: a server sometimes doesn't answer
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    data = r.read()
                break
            except OSError as e:
                print(f"{url}: {e}, {left} more tries", flush=True)
                if not left:
                    raise
    found = hashlib.sha256(data).hexdigest()
    if found != sha256:
        raise SystemExit(f"{path.name} has the SHA-256 {found}, and upstream.json says {sha256}")
    path.write_bytes(data)
    return path


if __name__ == "__main__":
    reminder = (ROOT / "reminder" / "requirements.txt").read_text(encoding="utf-8").split()[-1]
    if reminder != f"av=={PINS['pyav']['version']}":
        raise SystemExit(f"upstream.json has PyAV {PINS['pyav']['version']}, and reminder/requirements.txt has {reminder}. "
                         "README.md, A new version of PyAV, has the steps")
    recipe = PINS["recipe"]
    print(f"version={VERSION}\ntag={TAG}")
    print(f"recipe={recipe['repository']}/tree/{recipe['commit']}\ncopy={recipe['copy']}/tree/{recipe['commit']}")
    print("container=" + " ".join(PINS["container"]))
