"""Makes the two files that go beside the wheels in a release, in dist/:

  av-VERSION-sources.tar    archives/ has the source archives as they were downloaded: those of the recipe, PyAV's, those of
                            the container's libraries, and MSYS2's source packages. build/ has this repository. PyAV's
                            recipe with its patches isn't in it: upstream.json has its address and commit, and
                            scripts/prepare.py changes it
  av-VERSION-licences.txt   the licence texts found in those archives, one after another, and each text once

    python scripts/sources.py msys2

Run it after scripts/prepare.py and the recipe's scripts/grab.py. The folder msys2 is the one that the workflow makes: the
source packages, and in licences/ the texts that MSYS2 installs with its DLLs. Standard library only."""
import re
import sys
import tarfile
from pathlib import Path

from upstream import PINS, ROOT, VERSION

NAME = f"av-{VERSION}"
LICENCE = re.compile(r"(.*/)?(COPYING|LICEN[CS]E|COPYRIGHT|PATENTS|NOTICE)(v[0-9]|[._-][^/]*)?", re.IGNORECASE)
ASIDE = re.compile(r"/(examples|tests?|googletest)/")  # folders with nothing in them that gets into a wheel
COMMENT = re.compile(r"/\*.*?\*/|(?:^[ \t]*//.*\n)+", re.DOTALL | re.MULTILINE)
OURS = ("README.md", "LICENSE", "upstream.json", "scripts", "tools", "locks", "reminder", "docs", ".github")


def archives():
    work = ROOT / "work"
    recipe = sorted(p for p in (work / "recipe" / "source").iterdir() if ".tar." in p.name)
    return [*recipe, *sorted((work / "container").iterdir()), work / f"av-{PINS['pyav']['version']}.tar.gz"]


def licences(path):
    """[(file, text)] of the licence files in an archive. Without one, the notices at the top of its C files."""
    with tarfile.open(path) as tar:
        files = [m for m in tar if m.isfile() and not ASIDE.search(m.name)]

        def read(member):
            return tar.extractfile(member).read().decode("utf-8", "replace")

        found = [(m.name, read(m)) for m in files if LICENCE.fullmatch(m.name)]
        if not found:
            notices = [(m.name, COMMENT.search(read(m))) for m in files if m.name.endswith((".c", ".h"))]
            found = [(name, notice.group()) for name, notice in notices if notice and "opyright" in notice.group()]
    if not found:
        raise SystemExit(f"{path.name} has no licence that this script finds")
    return found


def main(msys2):
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    packages = sorted(msys2.glob("*.src.tar.zst"))
    texts = [(f"{path.name}: {name}", text) for path in archives() for name, text in licences(path)]
    texts += [(f"MSYS2's {p.relative_to(msys2 / 'licences').as_posix()}", p.read_text(encoding="utf-8", errors="replace"))
              for p in sorted((msys2 / "licences").rglob("*")) if p.is_file()]
    if not packages or not texts[-1][0].startswith("MSYS2's"):
        raise SystemExit(f"{msys2} has no source packages or no licences")
    files = {}  # {text: the files that have it}
    for name, text in texts:
        files.setdefault(text.replace("\r\n", "\n").strip("\n"), []).append(name)
    line = "=" * 100
    (dist / f"{NAME}-licences.txt").write_text(
        "\n".join(f"{line}\n{'\n'.join(names)}\n{line}\n\n{text}\n" for text, names in files.items()), encoding="utf-8")

    def ours(info):
        return None if "__pycache__" in info.name or "/.git/" in f"{info.name}/" else info

    source = ROOT / "work" / "recipe" / "source"
    with tarfile.open(dist / f"{NAME}-sources.tar", "w") as tar:
        for path in (*archives(), *packages, source / "config.guess", source / "config.sub"):
            tar.add(path, f"{NAME}-sources/archives/{path.name}")
        for part in OURS:
            tar.add(ROOT / part, f"{NAME}-sources/build/{part}", filter=ours)
    print(f"{len(texts)} licence files, {len(files)} different texts")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
