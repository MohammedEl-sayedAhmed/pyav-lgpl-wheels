# PyAV wheels without x264 and x265

These are wheels of [PyAV](https://github.com/PyAV-Org/PyAV) for Linux and Windows on x86-64, and for macOS 14 and later
on Apple silicon. Their FFmpeg is built without the GPL libraries x264 and x265, so it is under the LGPL, version 3 or
later. Nothing else is taken out. In PyAV's code only the version number is changed. This is not a project of PyAV or
FFmpeg.

A wheel has the version of its PyAV with `+lgpl1` at the end, such as `18.1.1+lgpl1`. It is one file for Python 3.11 and
later. The wheels are in the releases only, not on PyPI.

## How a wheel is made

The workflow [build.yml](.github/workflows/build.yml) does the same as PyAV's own two builds:

1. `scripts/prepare.py` gets [pyav-ffmpeg](https://github.com/PyAV-Org/pyav-ffmpeg), PyAV's recipe for FFmpeg, and
   PyAV's source package. It takes x264 and x265 out of the recipe, and prints the changes into the log. For Windows it
   also corrects the name of zlib's DLL in the recipe: MSYS2's compiler uses `libz-1.dll` since zlib 1.4, not `zlib1.dll`.
2. The recipe downloads the sources of FFmpeg and 16 other projects, and checks the SHA-256 of each one. One of them,
   bwlame 4.1.0, is gone from the internet, so `prepare.py` takes it from the sources of the release `18.1.1-1`.
3. FFmpeg is built on Linux (in the `manylinux_2_28` container) and on Windows (with MSYS2).
4. PyAV is built against it.

For macOS `scripts/macos.sh` does steps 3 and 4 with Xcode's compiler, in an environment without Homebrew. It also runs
on your own Mac, after the first two steps: `scripts/macos.sh python3.11`.

`prepare.py` finds what it takes out by name: the two packages, their two options for FFmpeg, and the recipe's change to
FFmpeg's `configure`, which let FFmpeg use the two without `--enable-gpl`. So a build that asks for one of them again
stops. The script also stops when the recipe isn't as it expects.

## What is checked

- `scripts/compare.py` compares the names of the libraries with the ones PyAV publishes. Only x264 and x265 may be
  missing, and nothing may be new. The finished wheel must then have exactly the libraries that were built, each one
  once and with the same machine code. On Linux it also has three of the container (libxcb, libXau and libdrm), and only
  their names are checked.
- `tools/check_wheel.py` runs on the finished wheel, on each system. FFmpeg must report the LGPL, and none of
  `--enable-gpl`, `--enable-nonfree`, `--enable-libx264` and `--enable-libx265`. No file may be x264 or x265. VP9, MPEG-4,
  Opus, AAC, MP3 and FLAC must encode and decode.
- On Windows and macOS the same script tries the H.264 encoder of the system, `h264_mf` or `h264_videotoolbox`, and prints
  whether it works. Windows Server and a virtual Mac may not have one, so that alone fails nothing.

## What a release has

| File | What it is |
|------|------------|
| `av-…-cp311-abi3-….whl` | the wheel, one for each system |
| `av-…-sources.tar` | the source archives of everything in the wheels as they were downloaded, PyAV's source package and this repository, but not PyAV's recipe |
| `av-…-licences.txt` | the licence texts of those projects |
| `SHA256SUMS` | the SHA-256 of each file |

The source archives are in the release itself, because a project can move or delete its own. PyAV's recipe isn't copied,
because it names no licence. It also has small patches for five projects: FFmpeg, GMP, libvpl, libvpx and AMF's headers.
The notes of each release link to it at its exact commit, and to the script that changes it. For this release:

- the recipe: <https://github.com/PyAV-Org/pyav-ffmpeg>, commit `11aa2e28d0f07657da5f7256ba59e1e9214f9009`
- a copy of it, should that address stop working: <https://github.com/MohammedEl-sayedAhmed/pyav-ffmpeg>, at the same commit
- the changes: `without_x26x` and `with_libz1` in [scripts/prepare.py](scripts/prepare.py)

Each file of a release also has an attestation, which says which commit and which run of the workflow made it:

```sh
gh attestation verify av-18.1.1+lgpl1-cp311-abi3-manylinux_2_28_x86_64.whl --repo MohammedEl-sayedAhmed/pyav-lgpl-wheels
```

To use other versions of the LGPL libraries, run `scripts/prepare.py`, change the recipe in `work/recipe` and build again.
Or put your own builds in place of the files in the wheel's `av.libs` folder. They need the same names, with the hash, and
have to use these names for each other too. On macOS the folder is `av/.dylibs`, the names have no hash, and a changed
library has to be signed again (`codesign --force --sign -`). LAME is a part of FFmpeg's libavcodec, so only a new build can change it.

Two groups of files come from the build systems, not from the recipe:

- The Linux wheel has libxcb, libXau and libdrm of the container, all three under the MIT License. The release has the
  source that their projects published, without the distribution's two small patches for libdrm.
- The Windows wheel has five DLLs of MSYS2, and the release has MSYS2's source packages for them. libiconv is under the
  LGPL, libwinpthread under the MIT and BSD licences, and zlib under its own. `libgcc_s_seh-1.dll` and `libstdc++-6.dll`
  belong to GCC. They are under the GPL, version 3 or later, with the GCC Runtime Library Exception.

## Make a release

1. Run the workflow *Build* on `main` with *release* ticked. When all the wheels are built, it waits for an approval.
2. Read the logs of each system, then approve. The workflow makes a draft: check its list of files.
3. Publish the draft. Its files don't change after that: a mistake gets a new `build` number.

## A new version of PyAV

Dependabot raises the version in `reminder/requirements.txt`. That is only a reminder: the build stops until
`upstream.json` has the same version.

1. In `upstream.json`, set PyAV's version, address and SHA-256, and set `build` to 1. PyAV's `scripts/ffmpeg-latest.json`
   names the version of the recipe it uses. Set the recipe's tag and commit, and the SHA-256 of its three published
   files. Change the commit in this file too, and bring the copy of the recipe up to date.
2. When the recipe is a new one, read what changed in it. Then run `scripts/prepare.py` and read the changes it prints. If
   it stops, its message says which part of the recipe is different. Correct the script for it.
3. Make the locks again: the command is at the top of each file in `locks/`. When a new cibuildwheel has another Python
   for Windows, or other versions of the container's three libraries, the build stops. Correct `upstream.json` for it.
4. Open a pull request. Its checks build all three wheels.

## What is pinned

These are pinned by hash: PyAV, the recipe, the libraries PyAV publishes, the source archives, `config.guess` and
`config.sub`, the container, the Python that builds the Windows wheel, the Python tools (`locks/`) and the actions.

These are not:

- the container's packages (`vim-common` for `xxd`), signed by the distribution
- MSYS2's compiler with its DLLs, and the source packages of those DLLs, signed by MSYS2. The log names their versions
- the image of the runner, with Xcode on macOS, and the Pythons on it that start the tools and build the wheel for macOS

## Licences

The files of this repository are under the [BSD 3-Clause License](LICENSE). It is not for the wheels: PyAV in them is under
its own BSD licence, FFmpeg under the LGPL, version 3 or later, and each of the other libraries under its own licence.
