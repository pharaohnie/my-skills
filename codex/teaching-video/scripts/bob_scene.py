"""Validate Bob solids, then export a complete teaching scene to a new directory."""
import argparse
import json
import subprocess
from pathlib import Path


def validate(report, expected):
    parts = report.get("parts")
    if not report.get("ok") or not parts or report.get("warnings"):
        raise ValueError(report.get("warnings") or report.get("error") or "No valid solids")
    if expected and set(parts) != set(expected):
        raise ValueError(f"Expected {expected}, got {list(parts)}")
    for name, part in parts.items():
        if (not part["watertight"] or part["volume"] <= 0 or
                part.get("components", 1) != expected.get(name, 1)):
            raise ValueError(f"Check solid {name}: {part}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--expect", nargs="+", default=[], help="All parts as name or name=count")
    p.add_argument("--cpu", action="store_true")
    args = p.parse_args()
    expected = {}
    for item in args.expect:
        name, sep, count = item.partition("=")
        expected[name] = int(count) if sep else 1
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    source = str(args.source.resolve(strict=True))
    cmd = ["bob", "eval"]
    raw = subprocess.check_output(cmd + ["--json", source], text=True)
    (out / "geometry.json").write_text(raw, encoding="utf8")
    validate(json.loads(raw), expected)
    preview = cmd + (["--cpu"] if args.cpu else [])
    subprocess.run(preview + ["--preview", "--frames", "1", "--render",
                              str(out / "preview.png"), source], check=True)
    subprocess.run(cmd + ["--scene", "--out", str(out / "scene.glb"), source], check=True)


if __name__ == "__main__":
    main()
