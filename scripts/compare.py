"""Compares the libraries we built with the ones PyAV publishes for the same recipe (upstream.json), and the libraries in
the finished wheel with the ones we built.

    python scripts/compare.py output/ffmpeg-manylinux-x86_64.tar.gz
    python scripts/compare.py ffmpeg/ffmpeg-manylinux-x86_64.tar.gz wheels/av-18.1.1+lgpl1-cp311-abi3-manylinux_2_28_x86_64.whl

Exactly x264 and x265 must be left out, and nothing may be new: anything else stops the build. A library with other
bytes is only listed. FFmpeg's own always differ, because their options do.

The tools that finish a wheel take a library that is missing from wherever the system has one. So the wheel must have
every library we built, and no others but the container's in CONTAINER."""
import hashlib
import re
import sys
import tarfile
import zipfile
from pathlib import Path

from upstream import PINS, ROOT, download

RENAMED = {"zlib1.dll": "libz-1.dll"}  # MSYS2's zlib, before version 1.4 and since
CONTAINER = re.compile(r"lib(xcb(-shape|-shm|-xfixes)?|Xau|drm)\.so\.[0-9.]+")


def libraries(path):
    """{name: SHA-256} of the shared libraries in a tarball, links left out."""
    found = {}
    with tarfile.open(path) as tar:
        for member in tar:
            name = member.name.rsplit("/", 1)[-1]
            if member.isfile() and re.search(r"\.dll$|\.so(\.|$)", name):
                found[name] = hashlib.sha256(tar.extractfile(member).read()).hexdigest()
    return found


def main(path):
    name, pins = Path(path).name, PINS["published"]
    ours = libraries(path)
    theirs = libraries(download(pins["url"] + name, ROOT / "work" / "published" / name, pins[name]))
    theirs = {RENAMED.get(n, n): sha256 for n, sha256 in theirs.items()}
    out, new = sorted(theirs.keys() - ours.keys()), sorted(ours.keys() - theirs.keys())
    print("the same:", *sorted(n for n in ours if ours[n] == theirs.get(n)))
    print("other bytes:", *sorted(n for n in ours if n in theirs and ours[n] != theirs[n]))
    print("left out:", *out)
    print("new:", *new)
    right = not new and {m.group() for n in out if (m := re.match(r"libx26[45]\b", n))} == {"libx264", "libx265"}
    return 0 if right and len(out) == 2 else 1


def finished(path, wheel):
    """The same for the wheel. In it the names have a part of a hash: libdav1d-89961af5.so.7.0.0."""
    ours = set(libraries(path))
    with zipfile.ZipFile(wheel) as z:
        found = {re.sub(r"-([0-9a-f]{32}|[0-9a-f]{8})(?=\.(so|dll))", "", n.split("/", 1)[1]) for n in z.namelist()
                 if re.match(r"av\.libs/.+\.(so|dll)", n)}
    out, new = sorted(ours - found), sorted(n for n in found - ours if not CONTAINER.fullmatch(n))
    print("built, and not in the wheel:", *out)
    print("in the wheel, and not built:", *new)
    print("the container's:", *sorted(n for n in found - ours if CONTAINER.fullmatch(n)))
    return 1 if out or new or not found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else finished(*sys.argv[1:]))
