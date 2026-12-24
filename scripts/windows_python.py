"""Puts the Python that builds the Windows wheel where cibuildwheel looks for it, checked against upstream.json. Without it
cibuildwheel gets it with a nuget.exe from an address without a version, and checks neither.

    python scripts/windows_python.py

Run it after the install of locks/host.txt. It stops when this cibuildwheel wants another Python, or looks elsewhere."""
import zipfile

from cibuildwheel.platforms import windows
from upstream import PINS, ROOT, download

BUILD = "cp311-win_amd64"


def main():
    pins = PINS["windows-python"]
    (wanted,) = [c for c in windows.all_python_configurations() if c.identifier == BUILD]
    if wanted.version != pins["version"]:
        raise SystemExit(f"cibuildwheel wants Python {wanted.version} for {BUILD}, and upstream.json has {pins['version']}")
    folder = windows.CIBW_CACHE_PATH / "nuget-cpython" / f"python.{wanted.version}"
    with zipfile.ZipFile(download(pins["url"], ROOT / "work" / "python.nupkg", pins["sha256"])) as z:
        z.extractall(folder)
    python = windows.install_cpython(wanted)  # finds it there, or gets it with nuget.exe
    if python != folder / "tools" / "python.exe" or (windows.CIBW_CACHE_PATH / "nuget.exe").exists():
        raise SystemExit(f"cibuildwheel doesn't take the Python in {folder}")
    print(f"cibuildwheel uses {python}")


if __name__ == "__main__":
    main()
