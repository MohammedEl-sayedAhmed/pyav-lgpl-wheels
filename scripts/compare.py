"""Compares the libraries we built with the ones PyAV publishes for the same recipe (upstream.json), and the libraries in
the finished wheel with the ones we built.

    python scripts/compare.py output/ffmpeg-manylinux-x86_64.tar.gz
    python scripts/compare.py ffmpeg/ffmpeg-manylinux-x86_64.tar.gz wheels/av-18.1.1+lgpl1-cp311-abi3-manylinux_2_28_x86_64.whl

By name, exactly x264 and x265 must be left out, and nothing may be new: anything else stops the build. A library with
other bytes is only listed. FFmpeg's own always differ, because their options do.

The tools that finish a wheel take a library that is missing from wherever the system has one. So the wheel must have
every library we built, once each and with the same machine code, and no others but the container's in CONTAINER. The
tools change a library's names and paths, but not its machine code."""
import hashlib
import re
import struct
import sys
import tarfile
import zipfile
from pathlib import Path

from upstream import PINS, ROOT, download

RENAMED = {"zlib1.dll": "libz-1.dll"}  # MSYS2's zlib, before version 1.4 and since
CONTAINER = re.compile(r"lib(xcb(-shape|-shm|-xfixes)?|Xau|drm)\.so\.[0-9.]+")


def code(data):
    """The machine code of a 64-bit library: section .text for Linux (ELF) and Windows (PE), __text for macOS (Mach-O)."""
    if data[:4] == b"\x7fELF":
        start, (size, count, names) = struct.unpack_from("<Q", data, 40)[0], struct.unpack_from("<HHH", data, 58)
        sections = [struct.unpack_from("<I20xQQ", data, start + i * size) for i in range(count)]  # name, offset, size
        names = sections[names][1]
        found = [data[at:at + size] for name, at, size in sections if data[names + name:names + name + 6] == b".text\0"]
    elif data[:4] == b"\xcf\xfa\xed\xfe":
        found, at = [], 32
        for _ in range(struct.unpack_from("<I", data, 16)[0]):  # the load commands
            kind, length = struct.unpack_from("<II", data, at)
            if kind == 0x19:  # a segment, with its sections: name, segment, address, size, offset
                sections = [struct.unpack_from("<16s16sQQI", data, at + 72 + 80 * i)
                            for i in range(struct.unpack_from("<I", data, at + 64)[0])]
                found += [data[start:start + size] for name, segment, _, size, start in sections
                          if name.rstrip(b"\0") == b"__text" and segment.rstrip(b"\0") == b"__TEXT"]
            at += length
    else:
        pe = struct.unpack_from("<I", data, 60)[0]
        count, optional = struct.unpack_from("<H12xH", data, pe + 6)
        # name, size, offset
        sections = [struct.unpack_from("<8s8xII", data, pe + 24 + optional + 40 * i) for i in range(count)]
        found = [data[at:at + size] for name, size, at in sections if name == b".text\0\0\0"]
    if len(found) != 1 or not found[0]:
        raise SystemExit("a library without machine code")
    return found[0]


def libraries(path, facts=lambda data: hashlib.sha256(data).hexdigest()):
    """{name: SHA-256, or other facts} of the shared libraries in a tarball, links left out."""
    found = {}
    with tarfile.open(path) as tar:
        for member in tar:
            name = member.name.rsplit("/", 1)[-1]
            if member.isfile() and re.search(r"\.dll$|\.dylib$|\.so(\.|$)", name):
                found[name] = facts(tar.extractfile(member).read())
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
    """The same for the wheel. In it a name has a part of a hash: av.libs/libdav1d-89961af5.so.7.0.0. On macOS it has none:
    av/.dylibs/libdav1d.7.dylib."""
    ours, found, wrong = libraries(path, code), {}, []
    with zipfile.ZipFile(wheel) as z:
        for full in z.namelist():
            if not re.search(r"\.dll$|\.dylib$|\.so(\.|$)", full, re.IGNORECASE) or re.fullmatch(r"av/.+\.abi3\.so", full):  # PyAV's own modules
                continue
            name = re.sub(r"-([0-9a-f]{32}|[0-9a-f]{8})(?=\.(so|dll))", "", full.removeprefix("av.libs/").removeprefix("av/.dylibs/"))
            if name in found or not full.startswith(("av.libs/", "av/.dylibs/")):
                wrong.append(full)
            found[name] = code(z.read(full))
    out, new = sorted(ours.keys() - found.keys()), sorted(found.keys() - ours.keys())
    container = [n for n in new if CONTAINER.fullmatch(n)]
    other = sorted(n for n in ours if n in found and ours[n] != found[n])
    print("built, and in the wheel with the same code:", *sorted(n for n in ours if n in found and n not in other))
    print("built, and not in the wheel:", *out)
    print("in the wheel with other code:", *other)
    print("in the wheel twice, or outside its folder of libraries:", *wrong)
    print("in the wheel, and not built:", *(n for n in new if n not in container))
    print("the container's:", *container)
    return 1 if out or other or wrong or len(new) > len(container) or not found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else finished(*sys.argv[1:]))
