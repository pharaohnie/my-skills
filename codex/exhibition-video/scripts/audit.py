#!/usr/bin/env python3
"""Local technical audit and independent review extracts. Python 3.9+, ffmpeg and ffprobe."""
import argparse
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
import re
import subprocess
import sys


def run(args):
    p = subprocess.run([str(x) for x in args], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True, errors="replace")
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-1200:] or f"{args[0]} failed")
    return p.stdout


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1048576), b""):
            h.update(part)
    return h.hexdigest()


def seconds(value):
    x = float(value)
    if not math.isfinite(x) or x < 0:
        raise ValueError("expected nonnegative seconds")
    return x


def check_srt(path, duration, errors):
    raw = path.read_text(encoding="utf-8-sig").strip()
    stamp = r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})"
    def ms(h, m, s, sub):
        return ((int(h)*60+int(m))*60+int(s))*1000+int(sub)
    count = 0
    prev = 0
    for i, block in enumerate(re.split(r"\n[ \t]*\n+", raw), 1):
        lines = block.splitlines()
        match = re.fullmatch(stamp+r"\s*-->\s*"+stamp, lines[1].strip()) if len(lines) > 2 else None
        if not match or not lines[0].strip().isdigit() or not "".join(lines[2:]).strip():
            errors.append(f"Invalid SRT block {i}")
            continue
        stamps = match.groups()
        a, b = ms(*stamps[:4]), ms(*stamps[4:])
        if a < prev or a >= b or b > round(duration*1000)+1:
            errors.append(f"SRT order, overlap, duration or bounds at block {i}")
        prev = b
        count += 1
    return {"name": path.name, "sha256": digest(path), "parsed_cues": count}


def extract(src, out, n, start, end, sound):
    # Separate folders keep the first pass blind. Never mux subtitles into the extracts.
    tag = f"{n:03d}_{start:.3f}-{end:.3f}"
    visual = out/"visual"
    visual.mkdir(exist_ok=True)
    base = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-xerror",
            "-ss", start, "-i", src, "-t", f"{end-start:.6f}", "-map_metadata", "-1", "-sn", "-dn"]
    mute = visual/(tag+".mp4")
    run(base+["-map", "0:V:0", "-an", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
              "-c:v", "libx264", "-crf", 15, "-preset", "veryfast", "-pix_fmt", "yuv420p", mute])
    # First 12 consecutive decoded frames. Use the clip for motion outside this strip.
    strip = visual/(tag+".jpg")
    run(["ffmpeg", "-nostdin", "-n", "-v", "error", "-i", mute, "-vf",
         "scale=384:-2,tile=3x4:padding=2", "-frames:v", 1, "-q:v", 2, strip])
    files = [mute, strip]
    if sound:
        (out/"listen").mkdir(exist_ok=True)
        wav = out/"listen"/(tag+".wav")
        run(base+["-map", "0:a:0", "-vn", "-c:a", "pcm_s24le", wav])
        files.append(wav)
    for f in files:
        if not f.is_file() or not f.stat().st_size:
            raise ValueError(f"Empty extract {f.name}")
    return {"start": start, "end": end, "files": [str(f.relative_to(out)) for f in files]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--out", type=Path, required=True, help="new directory")
    p.add_argument("--size", help="expected widthxheight, e.g. 1920x1080")
    p.add_argument("--fps", type=Fraction, help="expected average fps, e.g. 30000/1001")
    p.add_argument("--duration", type=seconds, help="expected video duration in seconds")
    p.add_argument("--tolerance", type=seconds, default=.1, help="seconds for duration and A/V end checks")
    p.add_argument("--audio", choices=["required", "optional", "absent"], default="optional")
    p.add_argument("--external-only", action="store_true", help="require --srt and reject embedded subtitle streams")
    p.add_argument("--srt", type=Path, help="UTF-8, sequential nonoverlapping SRT")
    p.add_argument("--spot", action="append", default=[], help="start:end in seconds, repeatable")
    a = p.parse_args()
    src = a.video.resolve(strict=True)
    if a.external_only and not a.srt:
        p.error("--external-only requires --srt")
    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                           "-of", "json", src]))
    streams = info["streams"]
    vs = [s for s in streams if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")]
    aa = [s for s in streams if s["codec_type"] == "audio"]
    if not vs:
        raise ValueError("No video stream")
    v = vs[0]
    size = f"{v['width']}x{v['height']}"
    duration = seconds(v.get("duration") or info["format"].get("duration", 0))
    if not duration:
        raise ValueError("Missing video duration")
    fps = v.get("avg_frame_rate", "0/0")
    errors, warnings = [], []
    if len(vs) > 1 or len(aa) > 1:
        warnings.append("Multiple streams. Check player track selection. Extracts use first video and first audio.")
    if a.size and size != a.size.lower():
        errors.append(f"Expected {a.size}, got {size}")
    if a.fps and (fps == "0/0" or abs(float(Fraction(fps)-a.fps)) > .001):
        errors.append(f"Expected {a.fps} fps, got {fps}")
    if a.duration is not None and abs(duration-a.duration) > a.tolerance:
        errors.append(f"Expected {a.duration} s, got {duration} s")
    if a.audio == "required" and not aa or a.audio == "absent" and aa:
        errors.append(f"Audio requirement violated ({a.audio})")
    if a.external_only and any(s["codec_type"] == "subtitle" for s in streams):
        errors.append("Embedded subtitle stream found")
    if aa:
        audio = aa[0]
        if "duration" in audio and "duration" in v:
            def end(s):
                return float(s.get("start_time", 0))+float(s["duration"])
            if abs(end(audio)-end(v)) > a.tolerance:
                warnings.append("Audio and video end times differ. Listen to the ending.")
        else:
            warnings.append("Missing per-stream duration. Verify A/V timing manually.")
    spots = []
    for pair in a.spot:
        start, stop = map(seconds, pair.split(":"))
        if not start < stop <= duration + .000001:
            raise ValueError(f"Out-of-range spot {pair}")
        spots.append((start, stop))
    report = {"source": src.name, "sha256": digest(src), "size": size, "fps": fps,
              "duration": duration, "audio_tracks": len(aa), "errors": errors,
              "warnings": warnings, "human_review": "pending", "spots": []}
    if a.srt:
        report["srt"] = check_srt(a.srt, duration, errors)
    a.out.mkdir(parents=True, exist_ok=False)
    try:
        run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", src, "-map", "0:V",
             "-map", "0:a?", "-f", "null", "-"])
        report["full_decode"] = True
    except RuntimeError as exc:
        errors.append(str(exc))
        report["full_decode"] = False
    if report["full_decode"]:
        for n, (start, stop) in enumerate(spots, 1):
            report["spots"].append(extract(src, a.out, n, start, stop, bool(aa)))
    if digest(src) != report["sha256"]:
        errors.append("Source changed during audit. Discard extracts.")
    report["technical_checks"] = "issues" if errors else "passed"
    target = a.out/"report.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"{target} | {len(errors)} errors, {len(warnings)} warnings | human review pending")
    return int(bool(errors))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, KeyError, ZeroDivisionError) as exc:
        print(f"Audit incomplete: {exc}", file=sys.stderr)
        sys.exit(2)
