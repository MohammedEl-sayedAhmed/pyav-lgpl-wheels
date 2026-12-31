"""Makes the folders that the builds start from, in work/:

  work/recipe   pyav-ffmpeg at its pinned commit, without x264 and x265 (without_x26x), and with the zlib that
                Windows needs today (with_libz1). source/ has the pinned config.guess and config.sub, so the recipe
                doesn't fetch today's, and the archives that only our own release still has (kept)
  work/pyav     PyAV's source package, with the version of our wheel, the locks and tools/
  work/container   the source archives of the three libraries that the Linux wheel gets from the build container

    python scripts/prepare.py

It prints the changes to the recipe. The recipe's own scripts/grab.py then downloads the other projects' sources into
work/recipe/source, and checks the SHA-256 of each one. Standard library and git only.
"""
import ast
import re
import shutil
import subprocess
import tarfile

from upstream import PINS, ROOT, VERSION, download

WORK = ROOT / "work"


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True)


def expect(right, what):
    if not right:
        raise SystemExit(f"The recipe isn't as expected: {what}. Read what changed in it, then correct scripts/prepare.py")


def replace(path, nodes):
    """Takes statements or list items out of a Python file, with the comment above them. {node: another to put there}"""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    for node, other in sorted(nodes.items(), key=lambda pair: -pair[0].lineno):
        start = node.lineno - 1
        while lines[start - 1].lstrip().startswith("#"):
            start -= 1
        keep = [" " * node.col_offset + ast.unparse(other) + "\n"] if other else []
        lines[start:node.end_lineno] = keep
    path.write_text("".join(lines), encoding="utf-8")


def without_x26x(recipe):
    """Takes x264 and x265 out of the recipe. Each step stops when it doesn't find exactly what it expects."""
    # the two packages, in the list codec_group
    path = recipe / "scripts" / "pkg.py"
    groups = [n.value.elts for n in ast.parse(path.read_text(encoding="utf-8")).body
              if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "codec_group"]
    expect(len(groups) == 1, "scripts/pkg.py has no list codec_group, or more than one")
    names = {n: next(ast.literal_eval(k.value) for k in n.keywords if k.arg == "name") for n in groups[0]}
    out = {n: None for n, name in names.items() if name in ("x264", "x265")}
    expect(sorted(names[n] for n in out) == ["x264", "x265"], "codec_group doesn't have x264 and x265 once each")
    replace(path, out)

    # the statements about them in main(): two add FFmpeg's options, and an if leaves x264 out on one system, where only
    # its else is still needed
    path = recipe / "scripts" / "build-ffmpeg.py"
    (main,) = [n for n in ast.parse(path.read_text(encoding="utf-8")).body if getattr(n, "name", "") == "main"]
    about = [n for n in main.body if re.search("x26[45]", ast.unparse(n))]
    options = [re.findall(r"--enable-\w+", ast.unparse(n)) for n in about]
    expect(sorted(options) == [[], ["--enable-libx264"], ["--enable-libx265"]], f"scripts/build-ffmpeg.py has {options}")
    choice = about[options.index([])]
    expect(isinstance(choice, ast.If) and len(choice.orelse) == 1, "scripts/build-ffmpeg.py chooses the packages otherwise")
    replace(path, {n: choice.orelse[0] if n is choice else None for n in about})

    # the change to FFmpeg's configure, which lets FFmpeg use the two without --enable-gpl
    path = recipe / "patches" / "ffmpeg.patch"
    parts = re.split(r"^(?=diff --git )", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    configure = [p for p in parts if p.startswith("diff --git a/configure ")]
    changed = {line[1:].strip() for p in configure for line in re.findall(r"^[-+](?![-+]{2} ).*", p, re.MULTILINE)}
    expect(len(configure) == 1 and changed == {"libx264", "libx265"}, f"the change to configure is about {changed}")
    path.write_text("".join(p for p in parts if p not in configure), encoding="utf-8")

    path = recipe / "patches" / "x265.patch"
    expect(path.exists(), "patches/x265.patch isn't there")
    path.unlink()

    # Other names are only in comments, and in code that runs for a package of that name
    for path in (recipe / "scripts" / "pkg.py", recipe / "scripts" / "build-ffmpeg.py", *(recipe / "patches").iterdir()):
        expect(not re.search(r"libx26[45]|[\"']x26[45]|^x26[45]", f"{path.name}\n{path.read_text(encoding='utf-8')}", re.MULTILINE),
               f"{path.name} still names x264 or x265")


def with_libz1(recipe):
    """MSYS2's compiler links with libz-1.dll since its zlib 1.4. The recipe still copies the DLL of before, zlib1.dll."""
    path = recipe / "scripts" / "build-ffmpeg.py"
    text = path.read_text(encoding="utf-8")
    expect(text.count('"zlib1.dll",') == 2, "scripts/build-ffmpeg.py doesn't copy zlib1.dll in two places")  # x86-64 and ARM
    path.write_text(text.replace('"zlib1.dll",', '"libz-1.dll",'), encoding="utf-8")


def recipe():
    folder, pins = WORK / "recipe", PINS["recipe"]
    folder.mkdir(parents=True)
    git("init", "--quiet", cwd=folder)
    git("fetch", "--quiet", "--depth=1", pins["repository"], pins["commit"], cwd=folder)
    git("checkout", "--quiet", "FETCH_HEAD", cwd=folder)
    without_x26x(folder)
    with_libz1(folder)
    git("--no-pager", "diff", "--irreversible-delete", cwd=folder)  # a deleted file by its name only
    shutil.copytree(ROOT / "locks", folder / "locks")
    for name in ("config.guess", "config.sub"):
        download(PINS["config"]["url"] + name, folder / "source" / name, PINS["config"][name])


def kept():
    """Source archives whose project is gone from the internet. The sources of an earlier release have them, and the
    recipe's scripts/grab.py checks the SHA-256 of each one as if it had downloaded it."""
    pins = PINS["kept"]
    sources = download(pins["url"], WORK / "kept.tar", pins["sha256"])
    with tarfile.open(sources) as tar:
        for name in pins["archives"]:
            (member,) = [m for m in tar if m.isfile() and m.name.endswith(f"/archives/{name}")]
            (WORK / "recipe" / "source" / name).write_bytes(tar.extractfile(member).read())
    sources.unlink()


def container():
    for pins in PINS["container"].values():
        download(pins["url"], WORK / "container" / pins["url"].rsplit("/", 1)[1], pins["sha256"])


def pyav():
    pins = PINS["pyav"]
    archive = download(pins["url"], WORK / f"av-{pins['version']}.tar.gz", pins["sha256"])
    with tarfile.open(archive) as tar:
        tar.extractall(WORK, filter="data")
    folder = WORK / "pyav"
    (WORK / f"av-{pins['version']}").rename(folder)
    about = folder / "av" / "about.py"
    old = about.read_text(encoding="utf-8")
    new = old.replace(f'"{pins["version"]}"', f'"{VERSION}"')
    if new == old:
        raise SystemExit(f"{about}: no version {pins['version']} to replace")
    about.write_text(new, encoding="utf-8")
    shutil.copytree(ROOT / "locks", folder / "locks")
    shutil.copytree(ROOT / "tools", folder / "tools")


if __name__ == "__main__":
    for made in (WORK / "recipe", WORK / "pyav"):
        if made.exists():
            raise SystemExit(f"{made} is there already: delete it first")
    recipe()
    kept()
    container()
    pyav()
    print(f"prepared {VERSION}")
