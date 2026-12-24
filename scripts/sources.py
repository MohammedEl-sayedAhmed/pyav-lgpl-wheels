"""Makes the two files that go beside the wheels in a release, in dist/:

  av-VERSION-sources.tar    the other projects' source archives as they were downloaded, PyAV's source package, and this
                            repository. PyAV's recipe isn't in it: upstream.json has its address and commit, and
                            scripts/prepare.py changes it
  av-VERSION-licences.txt   the licence files found in those archives, one after another

    python scripts/sources.py [another source archive ...]

Run it after scripts/prepare.py and the recipe's scripts/grab.py. Standard library only."""
import re
import sys
import tarfile
from pathlib import Path

from upstream import PINS, ROOT, VERSION

NAME = f"av-{VERSION}"
LICENCE = re.compile(r"[^/]+/(?:COPYING|LICEN[CS]E|COPYRIGHT|PATENTS|NOTICE)[^/]*", re.IGNORECASE)  # in an archive's top folder
OURS = ("README.md", "LICENSE", "upstream.json", "scripts", "tools", "locks", "reminder", "docs", ".github")


def archives(extra):
    found = sorted(p for p in (ROOT / "work" / "recipe" / "source").iterdir() if ".tar." in p.name)
    return [*found, ROOT / "work" / f"av-{PINS['pyav']['version']}.tar.gz", *map(Path, extra)]


def licences(path):
    """[(name, text)] of the licence files in an archive."""
    with tarfile.open(path) as tar:
        return [(m.name, tar.extractfile(m).read().decode("utf-8", "replace")) for m in tar
                if m.isfile() and LICENCE.fullmatch(m.name)]


def main(extra):
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    text, without = [], []
    for path in archives(extra):
        found = licences(path) if not path.name.endswith(".zst") else []  # MSYS2's: the project's own archive is inside
        without += [] if found else [path.name]
        text += [f"{'=' * 100}\n{path.name}: {name}\n{'=' * 100}\n\n{body.rstrip()}\n" for name, body in found]
    (dist / f"{NAME}-licences.txt").write_text("\n".join(text), encoding="utf-8")

    def ours(info):
        return None if "__pycache__" in info.name or "/.git/" in f"{info.name}/" else info

    source = ROOT / "work" / "recipe" / "source"
    with tarfile.open(dist / f"{NAME}-sources.tar", "w") as tar:
        for path in (*archives(extra), source / "config.guess", source / "config.sub"):
            tar.add(path, f"{NAME}-sources/archives/{path.name}")
        for part in OURS:
            tar.add(ROOT / part, f"{NAME}-sources/build/{part}", filter=ours)
    print("no licence file found in:", *without or ["none"])


if __name__ == "__main__":
    main(sys.argv[1:])
