#!/usr/bin/env python3
"""
Dani Creative Co. - Earshot Audio QA & Sync Audit Job (16 GB GitHub Runner)
Downloads a finished Reel from Google Drive by file ID using DRIVE_TOKEN_JSON,
runs earshot critique + timeline + annotated sheet PNG, and prints the scorecard.
"""
import argparse
import json
import os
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
    return (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file-id", required=True, help="Google Drive file ID of the MP4 to audit")
    ap.add_argument("--name", default="reel.mp4", help="Local filename for downloaded MP4")
    ap.add_argument("--out-dir", default="output", help="Output directory")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    video_path = out_dir / args.name
    download_drive_file(args.file_id, video_path)

    critique = run_cmd("EARSHOT CRITIQUE", ["earshot", "critique", str(video_path)])
    timeline = run_cmd("EARSHOT TIMELINE", ["earshot", "timeline", str(video_path)])
    sheet_path = out_dir / "earshot_sheet.png"
    run_cmd("EARSHOT SHEET", ["earshot", "sheet", str(video_path), "-o", str(sheet_path)])

    report_path = out_dir / "earshot_report.txt"
    report_path.write_text(
        f"FILE: {args.name} ({args.file_id})\n\n--- CRITIQUE ---\n{critique}\n\n--- TIMELINE ---\n{timeline}\n",
        encoding="utf-8",
    )
    print(f"REPORT_SAVED: {report_path}", flush=True)


if __name__ == "__main__":
    main()
