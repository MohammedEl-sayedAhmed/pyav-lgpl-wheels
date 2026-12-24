"""Unpacks the FFmpeg we built (tarballs/ffmpeg-*.tar.gz) into the folder that PyAV is built against.

    python tools/vendor.py /tmp/vendor

PyAV's own script for this downloads PyAV's FFmpeg when the file isn't there, so it isn't used."""
import os
import sys
import tarfile
from pathlib import Path

(archive,) = Path("tarballs").glob("ffmpeg-*.tar.gz")  # exactly one, or the build stops
folder = Path(sys.argv[1])
folder.mkdir(parents=True, exist_ok=True)
with tarfile.open(archive) as tar:
    tar.extractall(folder, filter="data")
for path in folder.rglob("*"):
    if path.is_file():
        os.utime(path)  # the tarball's files are from 1970, and a wheel (a ZIP file) can't say a year before 1980
print(f"{archive} is in {folder}")
