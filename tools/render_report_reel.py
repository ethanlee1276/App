"""Render the synthetic reception example only. No media inputs or publishing."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def validate(data):
    # Exact template keeps all external strings out of the filter language.
    stamp = dt.datetime.fromisoformat(data.pop("generated_at"))
    age = dt.datetime.now(dt.timezone.utc) - stamp
    if not dt.timedelta() <= age <= dt.timedelta(hours=24):
        raise ValueError
    reason = "Example One reached 6 receptions (over 5.5)."
    expected = dict(environment="fixture", sport="nfl", day="2025-09-07", game="AAA@BBB",
                    game_id="G1", provider="example", revision="r2", ticket=1, leg=1,
                    market="receptions", player_id="P1", settled_ts="2025-09-08T01:00:00",
                    brand="Qellys Book", platform="instagram", publish=False, topic="nfl/G1/E7",
                    event_id="E7", period="Q4", clock="02:15", reason=reason, leg_grade="won",
                    ticket_grade="lost", wins=0, losses=1, take_decimal=3.5, net_units=-1.0,
                    notional_units=1, clip=None, footage="blocked",
                    frames=["Qellys Book · NFL · AAA@BBB", reason,
                            "Game Report Parlay lost · -1 tracked units · 21+ · Bet responsibly"])
    if json.dumps(data, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError


def diagram():
    mint, white, orange = "0x69F4C7", "0xF3F7FF", "0xFFB088"
    filters = []

    def box(x, y, w, h, color, start=0):
        filters.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color={color}:t=fill:enable='gte(t,{start})'")

    def title(words, y, size, color=white, start=0, end=12):
        filters.append(f"drawtext=font='DejaVu Sans Bold':text='{words}':fontsize={size}:"
                       f"fontcolor={color}:x=(w-tw)/2:y={y}:enable='between(t,{start},{end})'")

    box(0, 0, 720, 76, orange)
    title("FIXTURE   /   REVIEW ONLY   /   DO NOT POST", 26, 23, "0x101928")
    title("QELLYS BOOK", 147, 32, mint)
    title("GAME REPORT PARLAY    /    AAA @ BBB", 211, 22)
    title("One catch away", 338, 66, end=3.99)
    title("Catch number six", 338, 62, mint, 4, 7.99)
    title("The ticket lost", 338, 66, orange, 8)
    title("Example One   ·   Over 5.5 receptions", 455, 30)
    box(52, 555, 616, 240, "0x183144")
    for i in range(6):
        x = 77 + i * 96
        box(x, 613, 86, 128, "0x36556B")
        start = 4 if i == 5 else i * 0.32
        box(x, 613, 86, 128, mint, start)
        filters.append(f"drawtext=text='{i+1}':fontsize=48:fontcolor=0x102237:"
                       f"x={x}+43-tw/2:y=652:enable='gte(t,{start})'")
    title("Five catches leave the leg open.", 860, 32, start=1.3, end=3.99)
    title("Q4   /   2 min 15 sec left   /   E7", 854, 30, start=4, end=7.99)
    title("The receptions leg won.", 922, 34, mint, 4, 7.99)
    title("One leg won. The other lost.", 854, 33, start=8)
    title("−1 tracked unit", 922, 44, orange, 8)
    title("Illustration only   ·   Fictional game and results", 1090, 23)
    title("21+   /   Bet responsibly", 1150, 24, mint)
    return ",".join(filters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate the fixture and output path without running FFmpeg or writing a video.")
    args = parser.parse_args()
    file = args.manifest
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 16384:
        raise ValueError
    data = json.loads(file.read_bytes())
    validate(data)
    dest = args.out.resolve() / "FIXTURE-review-only-E7.mp4"
    if not dest.parent.is_dir() or os.path.lexists(dest):
        raise ValueError
    if not args.dry_run:
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            movie = Path(tmp) / dest.name
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi",
                            "-i", "color=c=0x0D192A:s=720x1280:r=24:d=12", "-vf", diagram(),
                            "-an", "-c:v", "libx264", "-threads", "2", "-pix_fmt", "yuv420p",
                            "-metadata", "title=FIXTURE - REVIEW ONLY - DO NOT POST",
                            "-movflags", "+faststart", str(movie)], check=True, timeout=90)
            os.link(movie, dest)
    print(json.dumps(dict(environment="fixture", publish=False, dry_run=args.dry_run, output=str(dest))))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
        sys.exit("Blocked: invalid or stale fixture, unavailable encoder, or output conflict.")
