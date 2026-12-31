---
id: AgDR-0002
timestamp: 2026-12-31T09:37:00Z
status: executed
---

# A wheel for macOS on Apple silicon, built without cibuildwheel

> In the context of Sedjem's app for macOS, facing PyAV wheels for macOS that all have x264 and x265, I decided to build the wheel for Apple silicon with a script of our own around PyAV's recipe to achieve the same LGPL libraries on a third system, accepting a second way of building beside cibuildwheel.

## Context

- Sedjem's build for macOS stops at its licence check with PyAV's own wheel
  ([Sedjem's issue 270](https://github.com/MohammedEl-sayedAhmed/sedjem/issues/270)).
- PyAV's recipe builds for macOS too, and publishes `ffmpeg-macos-arm64.tar.gz`, so the comparison with it works as before.
- On Linux and Windows cibuildwheel gives a clean place to build in: a container, or a Python of its own. On macOS it builds
  on the runner itself, where Homebrew's libraries are.
- bwlame, which has LAME for FFmpeg, was deleted from GitHub before 31 December 2026. The recipe can't download it any
  more, so no wheel could be built, on any system.

## Options Considered

| Option | Pros | Cons |
|--------|------|------|
| A script with an empty environment, and `delocate` | Nothing of Homebrew can get in; runs the same on a developer's Mac | A second way of building |
| cibuildwheel, as for the other two | One way for all systems | Installs python.org's Python for the whole computer, without a hash; Homebrew's libraries have to be unlinked by hand, as PyAV does |

For bwlame:

| Option | Pros | Cons |
|--------|------|------|
| The copy in the sources of our release `18.1.1-1` | The same bytes, so the recipe's SHA-256 still checks it | A download of 280 MB for one small file |
| A newer recipe of PyAV, which uses another copy of LAME | Nothing to keep | Another FFmpeg than PyAV 18.1.1 is made for |

## Decision

Chosen: a script with an empty environment, and the kept copy of bwlame, because both leave the versions and the checks as
they are.

- Only Apple silicon. Nobody has asked for Intel Macs, and each system is one more build.
- macOS 14 is the oldest system, as in PyAV's own wheels for Apple silicon.
- The check `both wheels` keeps its name, since main's protection asks for it, and now covers macOS too.
- `build` is 2, since a release doesn't change after it is published. The wheels keep the version `18.1.1+lgpl1`.

## Consequences

- A release has a third wheel. Nothing of macOS or Xcode is in it, so it needs no other sources.
- The libraries in the wheel are signed ad hoc, by `delocate`. An app that contains them signs them again.
- When PyAV moves to a recipe without bwlame, `kept` in `upstream.json` can go.
