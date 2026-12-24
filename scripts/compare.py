"""Compares the libraries we built with the ones PyAV publishes for the same recipe (upstream.json).

    python scripts/compare.py output/ffmpeg-manylinux-x86_64.tar.gz

Exactly x264 and x265 must be left out, and nothing may be new: anything else stops the build. A library with other
bytes is only listed. FFmpeg's own always differ, because their options do."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

from upstream import PINS, ROOT, download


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
    out, new = sorted(theirs.keys() - ours.keys()), sorted(ours.keys() - theirs.keys())
    print("the same:", *sorted(n for n in ours if ours[n] == theirs.get(n)))
    print("other bytes:", *sorted(n for n in ours if n in theirs and ours[n] != theirs[n]))
    print("left out:", *out)
    print("new:", *new)
    right = not new and {m.group() for n in out if (m := re.match(r"libx26[45]\b", n))} == {"libx264", "libx265"}
    return 0 if right and len(out) == 2 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
