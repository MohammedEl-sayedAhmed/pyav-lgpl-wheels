#!/bin/bash
# Builds FFmpeg and PyAV's wheel for macOS on Apple silicon, from the folders that scripts/prepare.py and the recipe's
# scripts/grab.py made:
#
#   scripts/macos.sh python3.11       output/ffmpeg-macos-arm64.tar.gz and wheels/av-VERSION-cp311-abi3-macosx_14_0_arm64.whl
#
# macOS has no container, so everything runs in an environment with nothing of the shell's in it: Homebrew's folders aren't
# on the PATH, and pkg-config is the one of locks/macos.txt, which sees only the libraries built here. So no library of the
# computer can get into the wheel. 14.0 is the oldest macOS that PyAV's own wheels for Apple silicon run on.
# docs/agdr/AgDR-0002-macos-on-apple-silicon.md has the reasons.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
[ "$(uname -sm)" = "Darwin arm64" ] || { echo "This needs a Mac with Apple silicon"; exit 1; }

"$1" -m venv work/macos
clean() {
  env -i HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" PATH="$root/work/macos/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
    MACOSX_DEPLOYMENT_TARGET=14.0 ARCHFLAGS="-arch arm64" "$@"
}
clean python -m pip install --require-hashes -r locks/build.txt
clean python -m pip install --require-hashes -r locks/macos.txt

# FFmpeg and its libraries. The tarball has no pkg-config files that PyAV could use, so PyAV is built against the folder
(cd work/recipe && clean python scripts/build-ffmpeg.py "$root/work/vendor")
mkdir -p output wheels
cp work/recipe/output/ffmpeg-macos-arm64.tar.gz output/

# PyAV, and then the libraries into its wheel
(cd work/pyav && clean PKG_CONFIG_PATH="$root/work/vendor/lib/pkgconfig" \
  python -m pip wheel --no-build-isolation --no-deps --wheel-dir "$root/work/unrepaired" .)
clean delocate-wheel --require-archs arm64 --wheel-dir wheels work/unrepaired/av-*.whl
