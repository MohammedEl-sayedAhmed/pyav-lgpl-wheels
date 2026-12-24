---
id: AgDR-0001
timestamp: 2026-12-24T10:35:00Z
agent: claude-code
model: claude-opus-5-6
trigger: user-prompt
status: executed
---

# PyAV's own recipe, without x264 and x265

> In the context of programs that can't contain GPL parts and need PyAV, facing published wheels that all have x264 and x265, I decided to build PyAV with its own FFmpeg recipe minus these two to achieve wheels that otherwise have what PyAV's have, accepting a build to repeat for each new version of PyAV.

## Context

- PyAV's wheels on PyPI have x264 and x265 in them. Both are under the GPL. PyAV publishes none without them, and no
  other project on PyPI was found that does.
- PyAV builds its FFmpeg with a public recipe, [pyav-ffmpeg](https://github.com/PyAV-Org/pyav-ffmpeg). The recipe names
  no licence, so its files can't be copied into this repository.
- The LGPL asks for the source of a library, and for the scripts that build it.

## Options Considered

| Option | Pros | Cons |
|--------|------|------|
| PyAV's recipe, without the two | The same versions as in PyAV's wheels, so each build can be compared with them library by library | FFmpeg and 16 other projects are built here, on two systems, for each new version |
| PyAV against an LGPL build of FFmpeg from another project | No FFmpeg to build here | About 50 projects in it, each with its own licence; the old builds are deleted, so a pinned address stops working |
| Take the two libraries out of PyAV's wheels | Nothing to build | FFmpeg is linked to both, so it doesn't load without them |

## Decision

Chosen: PyAV's recipe without the two, because the wheels then have the same libraries as PyAV's own apart from these two,
and every build can check that. The other libraries are built again, so most of them have other bytes than PyAV's.

- `scripts/prepare.py` finds what it takes out by name, and stops when it doesn't find exactly what it expects. A patch
  would have to quote lines of the recipe and of FFmpeg, and it would fail on any change near them.
- One name in the recipe is corrected too. It copies `zlib1.dll` for Windows, and since zlib 1.4 MSYS2's compiler links
  with `libz-1.dll`. Without the correction the last build step takes that file from wherever the runner has one. So the
  finished wheel is also compared with the libraries that were built.
- The recipe isn't copied, and its patches for five projects aren't either. Each release links to it at its exact commit,
  and a fork keeps it in case that address stops working.
- A release has the source of every library in the wheels, also of the ones from the container and from MSYS2. Not every
  licence asks for that. But GCC's DLLs are under the GPL with an exception, and with their source in the release nobody
  has to judge how far the exception goes.
- The version is `18.1.1+lgpl1`. What comes after the `+` is Python's mark for a changed build, so nobody takes the file
  for the one on PyPI. PyPI doesn't accept such versions, so the wheels are in the releases of this repository.
- The files of this repository are under the BSD 3-Clause License, as PyAV's own code is.
- A release is started by hand on `main`. It waits for the owner's approval, and the owner publishes it. Its files can't
  change after that.
- What is downloaded is pinned by hash or by commit, apart from the exceptions in the README. cibuildwheel alone would
  get the Python for Windows and its own tools without a hash, so `scripts/windows_python.py` and `locks/cibw.txt` pin them.

## Consequences

- These wheels can't make H.264 or H.265 video with x264 or x265. They still read both. On Windows, `h264_mf` uses the
  encoder of the system.
- Each new version of PyAV needs a new build, and somebody who reads what changed in the recipe. Dependabot only reminds.
- A build needs the servers of more than 20 projects. When one doesn't answer, the run stops and is started again.

## Artifacts

- `.github/workflows/build.yml`, `upstream.json`, `scripts/`, `tools/`, `locks/`.
- [README.md](../../README.md) describes the build, the checks and a release.
- Issue [#1](https://github.com/MohammedEl-sayedAhmed/pyav-lgpl-wheels/issues/1).
