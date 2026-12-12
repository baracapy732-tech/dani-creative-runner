#!/usr/bin/env python3
"""
Dani Creative Co. - Earshot Audio QA & Beat-Grid Job (Studio v7.0, 16 GB GitHub Runner)
Supports two modes:
  1. Audio-first beat extraction (Stage 3):
       python3 jobs/earshot_audit.py --audio path/to/track.mp3 --out-dir output
       (or --file-id <DRIVE_AUDIO_ID> --audio-only)
     Outputs: beats.json + earshot_report.txt
  2. Finished video QA audit (Stage 7):
       python3 jobs/earshot_audit.py --file-id <DRIVE_MP4_ID> --name reel.mp4 --out-dir output
     Outputs: beats.json + earshot_report.txt + earshot_sheet.png
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path


def get_access_token(creds: dict) -> str:
    block = creds.get("installed") or creds.get("web") or creds
    payload = urllib.parse.urlencode({
        "client_id": creds.get("client_id") or block.get("client_id"),
        "client_secret": creds.get("client_secret") or block.get("client_secret"),
        "refresh_token": creds.get("refresh_token"),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=payload)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())["access_token"]


def download_drive_file(file_id: str, dest: Path) -> None:
    raw_token = os.environ.get("DRIVE_TOKEN_JSON", "").strip()
    if not raw_token:
        raise RuntimeError("DRIVE_TOKEN_JSON environment variable is empty.")
    token = get_access_token(json.loads(raw_token.lstrip("\ufeff")))
    url = f"https://www.googleapis.com/drive/v3/files/{file_id}?alt=media"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    print(f"DOWNLOADED: {dest} ({dest.stat().st_size / 1e6:.2f} MB)", flush=True)


def run_cmd(label: str, cmd: list[str]) -> str:
    print(f"\n========== {label} ==========", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.stdout:
        print(proc.stdout.strip(), flush=True)
    if proc.stderr:
        print(proc.stderr.strip(), file=sys.stderr, flush=True)
    print(f"[{label} exit_code={proc.returncode}]", flush=True)
    if proc.returncode != 0:
        err_detail = (proc.stderr or proc.stdout or "").strip()[:400]
        raise RuntimeError(f"{label} failed with exit code {proc.returncode}: {err_detail}")
    return proc.stdout or ""


def probe_duration(media_path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(media_path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        return round(float(proc.stdout.strip()), 3)
    except ValueError:
        return 0.0


def parse_beats_json(timeline_text: str, critique_text: str, media_path: Path) -> dict:
    """Normalize Earshot timeline & critique stdout into structured beats.json."""
    combined = f"{critique_text}\n{timeline_text}"
    bpm_match = re.search(r"(\d+(?:\.\d+)?)\s*BPM", combined, re.IGNORECASE)
    lufs_match = re.search(r"(-?\d+(?:\.\d+)?)\s*LUFS", combined, re.IGNORECASE)
    tp_match = re.search(r"TP\s*(-?\d+(?:\.\d+)?)\s*dBTP", combined, re.IGNORECASE)

    events = []
    # Match lines containing timestamps like 0:01.25 or 1.25s
    ts_pattern = re.compile(r"^\s*(?:(\d+):)?(\d+\.\d+)s?\b")
    for line in timeline_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = ts_pattern.search(stripped)
        if not m:
            continue
        mins = int(m.group(1)) if m.group(1) else 0
        secs = round(mins * 60.0 + float(m.group(2)), 3)
        events.append({"t": secs, "raw": stripped})

    # Deduplicate sorted beat/onset timestamps
    unique_times = sorted({e["t"] for e in events})
    return {
        "source": media_path.name,
        "duration_s": probe_duration(media_path),
        "bpm": float(bpm_match.group(1)) if bpm_match else None,
        "lufs": float(lufs_match.group(1)) if lufs_match else None,
        "true_peak_dbtp": float(tp_match.group(1)) if tp_match else None,
        "timestamps_s": unique_times,
        "events": events,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Studio v7.0 Earshot Beat-Grid & Audio QA Job")
    ap.add_argument("--file-id", default="", help="Google Drive file ID of MP4 or audio track")
    ap.add_argument("--audio", default="", help="Local audio/video file path (skips Drive download)")
    ap.add_argument("--audio-only", action="store_true", help="Audio-first Stage 3 mode (skip video sheet)")
    ap.add_argument("--name", default="media.mp4", help="Local filename for downloaded Drive file")
    ap.add_argument("--out-dir", default="output", help="Output directory")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.audio:
        media_path = Path(args.audio)
        if not media_path.exists():
            raise FileNotFoundError(f"Audio/media file not found: {media_path}")
    elif args.file_id:
        media_path = out_dir / args.name
        download_drive_file(args.file_id, media_path)
    else:
        raise SystemExit("Provide either --audio <path> or --file-id <drive_id>.")

    is_audio_only = args.audio_only or media_path.suffix.lower() in {".mp3", ".wav", ".m4a", ".flac", ".ogg"}

    critique = run_cmd("EARSHOT CRITIQUE", ["earshot", "critique", str(media_path)])
    timeline = run_cmd("EARSHOT TIMELINE", ["earshot", "timeline", str(media_path)])

    if not is_audio_only:
        sheet_path = out_dir / "earshot_sheet.png"
        run_cmd("EARSHOT SHEET", ["earshot", "sheet", str(media_path), "-o", str(sheet_path)])

    beats_data = parse_beats_json(timeline, critique, media_path)
    beats_path = out_dir / "beats.json"
    beats_path.write_text(json.dumps(beats_data, indent=2), encoding="utf-8")
    print(f"BEATS_JSON_SAVED: {beats_path} ({len(beats_data['timestamps_s'])} timestamps)", flush=True)

    report_path = out_dir / "earshot_report.txt"
    report_path.write_text(
        f"FILE: {media_path.name} ({args.file_id or 'local'})\n\n--- CRITIQUE ---\n{critique}\n\n--- TIMELINE ---\n{timeline}\n",
        encoding="utf-8",
    )
    print(f"REPORT_SAVED: {report_path}", flush=True)


if __name__ == "__main__":
    main()
