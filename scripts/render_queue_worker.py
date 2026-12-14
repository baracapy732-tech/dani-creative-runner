#!/usr/bin/env python3
"""
Dani Creative Co. Studio - Zero-Popup Drive Render Queue Worker
Polls Departments/Studio/_RENDER_QUEUE/ for *_bundle*.zip jobs, claims an atomic
.lock file, renders via EffectCraft headless CLI (Linux CPU, nice -n 5, NO --gpu),
packs final MP4 + full-res q=95 JPG keyframes into <job>_outputs.zip (< 9.8 MB),
uploads to _RENDER_OUT/, and moves the completed bundle to _RENDER_DONE/.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

CA_BUNDLE_PATH = "/etc/ssl/certs/ca-certificates.crt"
if not os.environ.get("REQUESTS_CA_BUNDLE", "").strip() and os.path.exists(CA_BUNDLE_PATH):
    os.environ["REQUESTS_CA_BUNDLE"] = CA_BUNDLE_PATH

import requests
from PIL import Image

USER_AGENT = (
    "Mozilla/5.0 (compatible; Google-Agent; "
    "+https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
)
DRIVE_API = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"

QUEUE_FOLDER_ID = os.environ.get("STUDIO_RENDER_QUEUE_ID", "1Do5LVLutCdSiBRJHGNImQOE1XUFW4E0g")
OUT_FOLDER_ID = os.environ.get("STUDIO_RENDER_OUT_ID", "1FQDf5MPrgdzM7bEZNBOkBraqcJP-rpFP")
DONE_FOLDER_ID = os.environ.get("STUDIO_RENDER_DONE_ID", "1iz6K5pS0onOwMkzsdQ8MDRN9kka0TETS")
LOCK_TTL_SECONDS = 25 * 60
MAX_ZIP_BYTES = int(9.6 * 1024 * 1024)


def load_token_dict(token_path: Optional[str]) -> Dict[str, Any]:
    raw_env = os.environ.get("DRIVE_TOKEN_JSON", "").strip()
    if raw_env:
        return json.loads(raw_env)
    if not token_path or not os.path.isfile(token_path):
        raise FileNotFoundError(f"Drive token not found (set DRIVE_TOKEN_JSON or pass --token): {token_path}")
    with open(token_path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def build_session(creds: Dict[str, Any]) -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    block = creds.get("installed") or creds.get("web") or creds
    payload = {
        "client_id": creds.get("client_id") or block.get("client_id"),
        "client_secret": creds.get("client_secret") or block.get("client_secret"),
        "refresh_token": creds.get("refresh_token"),
        "grant_type": "refresh_token",
    }
    token_uri = creds.get("token_uri") or block.get("token_uri") or "https://oauth2.googleapis.com/token"
    resp = s.post(token_uri, data=payload, timeout=30)
    resp.raise_for_status()
    access_token = resp.json()["access_token"]
    s.headers["Authorization"] = f"Bearer {access_token}"
    return s


def list_folder(session: requests.Session, folder_id: str) -> List[Dict[str, Any]]:
    params = {
        "q": f"'{folder_id}' in parents and trashed = false",
        "fields": "files(id,name,mimeType,size,modifiedTime)",
        "pageSize": 100,
    }
    resp = session.get(f"{DRIVE_API}/files", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("files", [])


def download_file(session: requests.Session, file_id: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with session.get(f"{DRIVE_API}/files/{file_id}", params={"alt": "media"}, stream=True, timeout=180) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    fh.write(chunk)


def upload_bytes(session: requests.Session, folder_id: str, name: str, data: bytes, mime_type: str) -> str:
    meta = json.dumps({"name": name, "parents": [folder_id]}).encode("utf-8")
    boundary = "===dani_creative_queue_boundary==="
    body = (
        f"--{boundary}\r\n"
        f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
    ).encode("utf-8") + meta + (
        f"\r\n--{boundary}\r\n"
        f"Content-Type: {mime_type}\r\n\r\n"
    ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")
    resp = session.post(
        f"{DRIVE_UPLOAD}?uploadType=multipart&fields=id,name",
        data=body,
        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
        timeout=300,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def move_file(session: requests.Session, file_id: str, from_folder: str, to_folder: str) -> None:
    resp = session.patch(
        f"{DRIVE_API}/files/{file_id}",
        params={"addParents": to_folder, "removeParents": from_folder, "fields": "id,parents"},
        timeout=30,
    )
    resp.raise_for_status()


def delete_file(session: requests.Session, file_id: str) -> None:
    session.delete(f"{DRIVE_API}/files/{file_id}", timeout=30)


def is_lock_fresh(lock_item: Dict[str, Any]) -> bool:
    mt = lock_item.get("modifiedTime", "")
    if not mt:
        return False
    try:
        dt = datetime.fromisoformat(mt.replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - dt).total_seconds()
        return age < LOCK_TTL_SECONDS
    except Exception:
        return False


def find_pending_jobs(session: requests.Session) -> List[Dict[str, Any]]:
    q_files = list_folder(session, QUEUE_FOLDER_ID)
    out_files = {f["name"] for f in list_folder(session, OUT_FOLDER_ID)}
    locks = {f["name"]: f for f in q_files if f["name"].endswith(".lock")}
    pending = []
    for f in sorted(q_files, key=lambda x: x.get("modifiedTime", "")):
        name = f["name"]
        if not name.endswith(".zip"):
            continue
        stem = name[:-4]
        out_zip_name = f"{stem}_outputs.zip"
        if out_zip_name in out_files:
            print(f"SKIP {name}: {out_zip_name} already exists in _RENDER_OUT/, moving to _RENDER_DONE/", flush=True)
            move_file(session, f["id"], QUEUE_FOLDER_ID, DONE_FOLDER_ID)
            continue
        lock_name = f"{stem}.lock"
        if lock_name in locks and is_lock_fresh(locks[lock_name]):
            print(f"SKIP {name}: active lock {lock_name} held by another worker", flush=True)
            continue
        pending.append(f)
    return pending


def package_outputs(out_dir: Path, stem: str) -> Path:
    mp4s = [p for p in sorted(out_dir.glob("*.mp4")) if not p.name.endswith("_raw.mp4") and not p.name.endswith(".silent.mp4")]
    if not mp4s:
        raise RuntimeError(f"No mastered MP4 found in {out_dir}")
    master_mp4 = mp4s[-1]

    kf_jpgs: List[Path] = []
    for png in sorted(out_dir.glob("*kf*.png")):
        jpg = png.with_suffix(".jpg")
        Image.open(png).convert("RGB").save(jpg, format="JPEG", quality=95)
        kf_jpgs.append(jpg)
    for jpg in sorted(out_dir.glob("*kf*.jpg")):
        if jpg not in kf_jpgs:
            kf_jpgs.append(jpg)

    out_zip = out_dir / f"{stem}_outputs.zip"
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.write(master_mp4, arcname=master_mp4.name)
        for kf in kf_jpgs:
            zf.write(kf, arcname=kf.name)

    if out_zip.stat().st_size > MAX_ZIP_BYTES:
        preview_mp4 = out_dir / f"{master_mp4.stem}_preview.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(master_mp4),
                "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                str(preview_mp4),
            ],
            check=True,
        )
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.write(preview_mp4, arcname=master_mp4.name)
            for kf in kf_jpgs:
                zf.write(kf, arcname=kf.name)
    return out_zip


def process_job(session: requests.Session, job: Dict[str, Any], worker_name: str) -> None:
    name = job["name"]
    stem = name[:-4]
    lock_name = f"{stem}.lock"
    lock_payload = json.dumps({
        "worker": worker_name,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "job": name,
    }).encode("utf-8")
    lock_id = upload_bytes(session, QUEUE_FOLDER_ID, lock_name, lock_payload, "application/json")
    print(f"CLAIMED {name} (lock_id={lock_id}) on {worker_name}", flush=True)

    work_dir = Path(tempfile.mkdtemp(prefix=f"studio_job_{stem}_"))
    try:
        bundle_path = work_dir / name
        download_file(session, job["id"], bundle_path)
        extract_dir = work_dir / "bundle"
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(bundle_path, "r") as zf:
            zf.extractall(extract_dir)

        scripts = sorted(extract_dir.glob("render_*.py"))
        if not scripts:
            scripts = sorted(extract_dir.rglob("render_*.py"))
        if not scripts:
            raise FileNotFoundError(f"No render_*.py script found inside {name}")
        render_script = scripts[0]
        run_cwd = render_script.parent

        env = os.environ.copy()
        env.setdefault("EFFECTCRAFT_CPU_INFLIGHT", "2")
        print(f"RUNNING {render_script.name} in {run_cwd}...", flush=True)
        proc = subprocess.run(
            [sys.executable, str(render_script)],
            cwd=str(run_cwd),
            env=env,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"{render_script.name} exited with code {proc.returncode}")

        out_dir = run_cwd / "outputs"
        out_zip = package_outputs(out_dir, stem)
        mb = out_zip.stat().st_size / 1048576.0
        print(f"UPLOADING {out_zip.name} ({mb:.2f} MB) to _RENDER_OUT/...", flush=True)
        out_id = upload_bytes(session, OUT_FOLDER_ID, out_zip.name, out_zip.read_bytes(), "application/zip")
        print(f"UPLOADED {out_zip.name} -> Drive ID {out_id}", flush=True)

        move_file(session, job["id"], QUEUE_FOLDER_ID, DONE_FOLDER_ID)
        print(f"DONE {name} -> moved to _RENDER_DONE/", flush=True)
    except Exception:
        tb = traceback.format_exc()
        print(f"JOB FAILED ({name}):\n{tb}", file=sys.stderr, flush=True)
        try:
            upload_bytes(session, OUT_FOLDER_ID, f"{stem}_error.txt", tb.encode("utf-8"), "text/plain")
        except Exception:
            pass
        raise
    finally:
        try:
            delete_file(session, lock_id)
        except Exception:
            pass
        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Dani Creative Co. Zero-Popup Render Queue Worker")
    ap.add_argument("--token", default="", help="Path to drive_token.json (or set DRIVE_TOKEN_JSON env var)")
    ap.add_argument("--check-only", action="store_true", help="Exit 0 with QUEUE_HAS_JOBS=true/false")
    ap.add_argument("--once", action="store_true", help="Process all currently queued jobs and exit")
    ap.add_argument("--worker", default="github-actions", help="Worker label written into .lock files")
    args = ap.parse_args()

    creds = load_token_dict(args.token or None)
    session = build_session(creds)
    pending = find_pending_jobs(session)

    if args.check_only:
        has_jobs = "true" if pending else "false"
        print(f"PENDING_COUNT={len(pending)}", flush=True)
        gh_out = os.environ.get("GITHUB_OUTPUT", "")
        if gh_out:
            with open(gh_out, "a", encoding="utf-8") as fh:
                fh.write(f"has_jobs={has_jobs}\n")
        return

    if not pending:
        print("Queue empty. Nothing to render.", flush=True)
        return

    for job in pending:
        process_job(session, job, args.worker)


if __name__ == "__main__":
    main()
