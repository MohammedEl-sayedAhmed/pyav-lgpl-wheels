"""Checks an installed wheel, on the system it is for: its version, its licence as FFmpeg reports it, that x264 and
x265 aren't in it, and that the encoders in VIDEO and SOUND work. On Windows and macOS it also tries the H.264 encoder of
the system.

    python tools/check_wheel.py 18.1.1+lgpl1

Exit status 1 with the reasons when something is wrong. It needs the wheel and the standard library only."""
import importlib.metadata
import io
import re
import sys
from fractions import Fraction

import av

LICENCE = "LGPL version 3 or later"
FORBIDDEN = re.compile(r"--enable-(?:gpl|nonfree|libx264|libx265)\b")
VIDEO = (("libvpx-vp9",), ("mpeg4",))
SYSTEM = {"win32": "h264_mf", "darwin": "h264_videotoolbox"}  # the H.264 encoder that the system brings
SOUND = (("libopus", "flt", 48000), ("aac", "fltp", 48000), ("libmp3lame", "fltp", 44100), ("flac", "s16", 16000))


def pictures(name):
    """Ten pictures through an encoder and back."""
    data = io.BytesIO()
    with av.open(data, "w", format="matroska") as c:
        s = c.add_stream(name, rate=10)
        s.width, s.height, s.pix_fmt = 320, 240, "yuv420p"
        s.bit_rate = 500_000  # PyAV's default is 0, and h264_mf doesn't open with that
        for i in range(10):
            frame = av.VideoFrame(320, 240, "yuv420p")
            for plane in frame.planes:
                plane.update(bytes([16 + 20 * i]) * plane.buffer_size)
            frame.pts, frame.time_base = i, Fraction(1, 10)
            c.mux(s.encode(frame))
        c.mux(s.encode(None))
    data.seek(0)
    with av.open(data) as c:
        found = sum(1 for _ in c.decode(video=0))
    if found != 10:
        raise ValueError(f"{found} of 10 pictures came back")


def sound(name, sample_format, rate):
    """One second of silence through an encoder and back."""
    data = io.BytesIO()
    with av.open(data, "w", format="matroska") as c:
        s = c.add_stream(name, rate=rate)
        s.layout = "mono"
        frame = av.AudioFrame(format=sample_format, layout="mono", samples=rate)
        for plane in frame.planes:
            plane.update(bytes(plane.buffer_size))
        frame.sample_rate, frame.pts, frame.time_base = rate, 0, Fraction(1, rate)
        fitted = av.AudioResampler(format=sample_format, layout="mono", rate=rate,
                                   frame_size=s.codec_context.frame_size or 1024)
        for f in [*fitted.resample(frame), *fitted.resample(None)]:
            c.mux(s.encode(f))
        c.mux(s.encode(None))
    data.seek(0)
    with av.open(data) as c:
        seconds = sum(f.samples / f.sample_rate for f in c.decode(audio=0))
    if not 0.9 < seconds < 1.2:
        raise ValueError(f"{seconds:.2f} s of 1 s came back")


def problems(version):
    found = []
    if av.__version__ != version:
        found.append(f"the version is {av.__version__}, not {version}")
    for library, facts in av._core.library_meta.items():
        if facts["license"] != LICENCE:
            found.append(f"{library} says {facts['license']}")
        found += [f"{library} was made with {option}" for option in FORBIDDEN.findall(facts["configuration"])]
    files = [str(f) for f in importlib.metadata.files("av") or ()]
    if not any("avcodec" in f for f in files):
        found.append("the wheel's list of files has no libavcodec, so it can't be checked")
    found += [f"the wheel has {f}" for f in files if re.search(r"x26[45]", f)]
    found += [f"the encoder {n} is there" for n in ("libx264", "libx264rgb", "libx265") if n in av.codecs_available]
    for check, encoders in (pictures, VIDEO), (sound, SOUND):
        for args in encoders:
            try:
                check(*args)
                print(f"{args[0]}: works")
            except Exception as e:
                found.append(f"{args[0]} doesn't work: {type(e).__name__}: {e}")
    system = SYSTEM.get(sys.platform)
    if system and system not in av.codecs_available:
        found.append(f"{system}, the H.264 encoder of the system, isn't built in")
    elif system:
        try:
            pictures(system)
            print(f"{system}: works")
        except Exception as e:  # Windows Server, Windows N and a virtual Mac may have none: not the wheel's fault
            print(f"{system}: doesn't work on this computer ({type(e).__name__}: {e})")
    return found


if __name__ == "__main__":
    wrong = problems(sys.argv[1])
    print("\n".join(f"WRONG: {p}" for p in wrong) or f"av {av.__version__}: all checks passed")
    sys.exit(1 if wrong else 0)
