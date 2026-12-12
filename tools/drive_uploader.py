#!/usr/bin/env python3
"""
Mission Control - Resumable Google Drive Large-File Uploader & Downloader (Zero 10 MB Cap)
Uploads files of any size (30 MB, 500 MB, multi-GB) directly to Google Drive
using 8 MiB resumable chunks via saved OAuth2 refresh token, and downloads
private client assets by file ID or folder ID without committing them to git.

Commands:
  python3 drive_uploader.py check --token drive_token.json
  python3 drive_uploader.py upload --token drive_token.json --file video.mp4 --folder-id FOLDER_ID [--name title.mp4]
  python3 drive_uploader.py upload --token drive_token.json --file video.mp4 --update-file-id FILE_ID
  python3 drive_uploader.py download --token drive_token.json --file-id FILE_ID --out path/to/file
  python3 drive_uploader.py download --token drive_token.json --folder-id FOLDER_ID --out-dir work_inputs
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

CA_BUNDLE_PATH = "/etc/ssl/certs/ca-certificates.crt"
if not os.environ.get("REQUESTS_CA_BUNDLE", "").strip() and os.path.exists(CA_BUNDLE_PATH):
    os.environ["REQUESTS_CA_BUNDLE"] = CA_BUNDLE_PATH

import requests

USER_AGENT = (
    "Mozilla/5.0 (compatible; Google-Agent; "
    "+https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
)
DEFAULT_TOKEN_URI = "https://oauth2.googleapis.com/token"
DRIVE_API_BASE = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"

CHUNK_SIZE = 8 * 1024 * 1024  # 8 MiB (strict multiple of 256 KiB)
DOWNLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MiB
DEFAULT_TIMEOUT = 60
UPLOAD_TIMEOUT = 300
MAX_RETRIES = 4


def fail(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def build_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    ca = os.environ.get("REQUESTS_CA_BUNDLE", "").strip()
    s.verify = ca if (ca and os.path.exists(ca)) else True
    return s


def load_creds(token_path: str) -> Dict[str, Any]:
    if not os.path.isfile(token_path):
        fail(f"Token file not found: {token_path}")
    try:
        with open(token_path, "r", encoding="utf-8-sig") as fh:
            creds = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"Failed to read token JSON '{token_path}': {exc}")
    if not isinstance(creds, dict):
        fail(f"Token file '{token_path}' must contain a JSON object.")
    return creds


def refresh_access_token(session: requests.Session, creds: Dict[str, Any]) -> str:
    block = creds.get("installed") or creds.get("web") or creds
    payload = {
        "client_id": creds.get("client_id") or block.get("client_id"),
        "client_secret": creds.get("client_secret") or block.get("client_secret"),
        "refresh_token": creds.get("refresh_token"),
        "grant_type": "refresh_token",
    }
    missing = [k for k, v in payload.items() if not v]
    if missing:
        fail(f"Token JSON missing required field(s): {', '.join(missing)}")

    token_uri = creds.get("token_uri") or block.get("token_uri") or DEFAULT_TOKEN_URI
    try:
        resp = session.post(token_uri, data=payload, timeout=DEFAULT_TIMEOUT)
    except requests.RequestException as exc:
        fail(f"Network error during OAuth token refresh: {exc}")

    try:
        data = resp.json()
    except ValueError:
        data = {"error_description": resp.text[:300]}

    if resp.status_code != 200 or "access_token" not in data:
        err = data.get("error", f"HTTP {resp.status_code}")
        desc = data.get("error_description", "Unknown OAuth refresh error")
        hint = (
            " (If your OAuth app is in Testing mode, refresh tokens expire after 7 days.)"
            if err == "invalid_grant"
            else ""
        )
        fail(f"OAuth token refresh failed [{err}]: {desc}{hint}")
    return data["access_token"]


def init_authed_session(token_path: str) -> Tuple[requests.Session, Dict[str, Any]]:
    creds = load_creds(token_path)
    session = build_session()
    token = refresh_access_token(session, creds)
    session.headers["Authorization"] = f"Bearer {token}"
    return session, creds


def parse_range_end(range_header: str) -> Optional[int]:
    m = re.search(r"bytes=0-(\d+)", range_header or "")
    return int(m.group(1)) if m else None


def query_upload_offset(session: requests.Session, upload_url: str, total_size: int) -> int:
    resp = session.put(
        upload_url,
        headers={"Content-Length": "0", "Content-Range": f"bytes */{total_size}"},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code == 308:
        end = parse_range_end(resp.headers.get("Range", ""))
        return (end + 1) if end is not None else 0
    if resp.status_code in (200, 201):
        return total_size
    return 0


def cmd_check(token_path: str) -> None:
    session, _ = init_authed_session(token_path)
    resp = session.get(
        f"{DRIVE_API_BASE}/about",
        params={"fields": "user(displayName,emailAddress),storageQuota(limit,usage)"},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code != 200:
        fail(f"Drive check failed ({resp.status_code}): {resp.text}")
    info = resp.json()
    user = info.get("user", {})
    quota = info.get("storageQuota", {})
    limit_tb = int(quota.get("limit", 0)) / (1024 ** 4)
    usage_gb = int(quota.get("usage", 0)) / (1024 ** 3)
    print(f"Drive Auth OK: {user.get('displayName')} ({user.get('emailAddress')})")
    print(f"Storage: {usage_gb:.2f} GB used / {limit_tb:.2f} TB limit")


def _download_single_file(
    session: requests.Session,
    creds: Dict[str, Any],
    file_id: str,
    dest_path: str,
) -> str:
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    url = f"{DRIVE_API_BASE}/files/{file_id}"
    for attempt in range(MAX_RETRIES):
        try:
            with session.get(
                url,
                params={"alt": "media", "supportsAllDrives": "true"},
                stream=True,
                timeout=UPLOAD_TIMEOUT,
            ) as resp:
                if resp.status_code == 401 and attempt < MAX_RETRIES - 1:
                    new_tok = refresh_access_token(session, creds)
                    session.headers["Authorization"] = f"Bearer {new_tok}"
                    continue
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                if resp.status_code != 200:
                    fail(f"Download failed for {file_id} ({resp.status_code}): {resp.text[:300]}")
                with open(dest_path, "wb") as out_fh:
                    for chunk in resp.iter_content(chunk_size=DOWNLOAD_CHUNK_SIZE):
                        if chunk:
                            out_fh.write(chunk)
            size_mb = os.path.getsize(dest_path) / 1e6
            print(f"DOWNLOADED: {dest_path} ({size_mb:.2f} MB)", flush=True)
            return dest_path
        except requests.RequestException as exc:
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            fail(f"Network error downloading {file_id}: {exc}")
    fail(f"Download retries exhausted for {file_id}")
    return dest_path


def _list_folder_files(
    session: requests.Session,
    creds: Dict[str, Any],
    folder_id: str,
) -> List[Dict[str, Any]]:
    files: List[Dict[str, Any]] = []
    page_token: Optional[str] = None
    query = (
        f"'{folder_id}' in parents and trashed = false "
        "and mimeType != 'application/vnd.google-apps.folder'"
    )
    while True:
        params: Dict[str, Any] = {
            "q": query,
            "fields": "nextPageToken,files(id,name,mimeType,size)",
            "pageSize": 100,
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if page_token:
            params["pageToken"] = page_token
        resp = session.get(f"{DRIVE_API_BASE}/files", params=params, timeout=DEFAULT_TIMEOUT)
        if resp.status_code == 401:
            new_tok = refresh_access_token(session, creds)
            session.headers["Authorization"] = f"Bearer {new_tok}"
            resp = session.get(f"{DRIVE_API_BASE}/files", params=params, timeout=DEFAULT_TIMEOUT)
        if resp.status_code != 200:
            fail(f"Failed to list folder {folder_id} ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        files.extend(data.get("files", []))
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return files


def cmd_download(
    token_path: str,
    file_id: Optional[str],
    out_path: Optional[str],
    folder_id: Optional[str],
    out_dir: Optional[str],
) -> List[str]:
    if bool(file_id) == bool(folder_id):
        fail("Specify exactly one of --file-id (with --out) or --folder-id (with --out-dir).")

    session, creds = init_authed_session(token_path)
    downloaded: List[str] = []

    if file_id:
        if not out_path:
            fail("--out is required when using --file-id.")
        downloaded.append(_download_single_file(session, creds, file_id, out_path))
        return downloaded

    assert folder_id is not None
    target_dir = out_dir or "work_inputs"
    os.makedirs(target_dir, exist_ok=True)
    items = _list_folder_files(session, creds, folder_id)
    if not items:
        print(f"No downloadable files found in Drive folder {folder_id}.", flush=True)
        return downloaded

    for item in items:
        mime = item.get("mimeType", "")
        if mime.startswith("application/vnd.google-apps."):
            print(f"SKIPPING Google Workspace native file: {item.get('name')} ({mime})", flush=True)
            continue
        safe_name = os.path.basename(item.get("name") or item["id"])
        dest = os.path.join(target_dir, safe_name)
        downloaded.append(_download_single_file(session, creds, item["id"], dest))
    print(f"DOWNLOAD_FOLDER_OK: {len(downloaded)} file(s) -> {target_dir}", flush=True)
    return downloaded


def cmd_upload(
    token_path: str,
    file_path: str,
    folder_id: Optional[str],
    update_file_id: Optional[str],
    name: Optional[str],
    mime_type: Optional[str],
) -> Dict[str, Any]:
    if not os.path.isfile(file_path):
        fail(f"File not found: {file_path}")
    file_size = os.path.getsize(file_path)
    if file_size <= 0:
        fail(f"Cannot upload empty (0-byte) file: {file_path}")

    session, creds = init_authed_session(token_path)
    title = name or os.path.basename(file_path)
    mime = mime_type or mimetypes.guess_type(title)[0] or "application/octet-stream"

    if update_file_id:
        init_url = f"{DRIVE_UPLOAD_URL}/{update_file_id}"
        method = "PATCH"
        metadata: Dict[str, Any] = {"name": title}
    else:
        init_url = DRIVE_UPLOAD_URL
        method = "POST"
        metadata = {"name": title}
        if folder_id:
            metadata["parents"] = [folder_id]

    init_headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Type": mime,
        "X-Upload-Content-Length": str(file_size),
    }
    init_resp = session.request(
        method,
        init_url,
        params={
            "uploadType": "resumable",
            "supportsAllDrives": "true",
            "fields": "id,name,size,webViewLink",
        },
        headers=init_headers,
        json=metadata,
        timeout=DEFAULT_TIMEOUT,
    )
    if init_resp.status_code not in (200, 201):
        fail(f"Failed to start resumable upload ({init_resp.status_code}): {init_resp.text}")

    upload_url = init_resp.headers.get("Location")
    if not upload_url:
        fail("Drive API did not return resumable upload Location header.")

    t0 = time.time()
    offset = 0
    with open(file_path, "rb") as fh:
        while offset < file_size:
            fh.seek(offset)
            chunk = fh.read(CHUNK_SIZE)
            if not chunk:
                break
            end = offset + len(chunk) - 1
            headers = {
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {offset}-{end}/{file_size}",
                "Content-Type": mime,
            }

            completed_result = None
            for attempt in range(MAX_RETRIES):
                try:
                    resp = session.put(upload_url, headers=headers, data=chunk, timeout=UPLOAD_TIMEOUT)
                except requests.RequestException as exc:
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(2 ** attempt)
                        offset = query_upload_offset(session, upload_url, file_size)
                        break
                    fail(f"Network error during upload: {exc}")

                if resp.status_code in (200, 201):
                    completed_result = resp.json()
                    break
                if resp.status_code == 308:
                    confirmed_end = parse_range_end(resp.headers.get("Range", ""))
                    offset = (confirmed_end + 1) if confirmed_end is not None else (end + 1)
                    print(f"Uploaded {offset/1e6:.2f} / {file_size/1e6:.2f} MB...", flush=True)
                    break
                if resp.status_code == 401 and attempt < MAX_RETRIES - 1:
                    new_tok = refresh_access_token(session, creds)
                    session.headers["Authorization"] = f"Bearer {new_tok}"
                    continue
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    offset = query_upload_offset(session, upload_url, file_size)
                    break
                fail(f"Chunk upload failed ({resp.status_code}): {resp.text}")

            if completed_result is not None:
                remote_size = int(completed_result.get("size", 0))
                if remote_size and remote_size != file_size:
                    fail(f"Size mismatch: local={file_size}, Drive={remote_size}")
                print(
                    f"UPLOADED SUCCESSFULLY: {completed_result.get('name')} "
                    f"({file_size/1e6:.2f} MB) in {time.time()-t0:.1f}s\n"
                    f"FILE ID: {completed_result.get('id')}\n"
                    f"VIEW URL: {completed_result.get('webViewLink')}",
                    flush=True,
                )
                return completed_result

    fail("Upload loop exited without completion.")
    return {}


def main() -> None:
    ap = argparse.ArgumentParser(description="Mission Control Resumable Google Drive Uploader & Downloader")
    sub = ap.add_subparsers(dest="cmd", required=True)

    chk = sub.add_parser("check", help="Verify drive_token.json and quota")
    chk.add_argument("--token", required=True)

    up = sub.add_parser("upload", help="Upload or overwrite a file of any size")
    up.add_argument("--token", required=True)
    up.add_argument("--file", required=True)
    up.add_argument("--folder-id", help="Target Drive folder ID")
    up.add_argument("--update-file-id", help="Existing Drive file ID to overwrite in place")
    up.add_argument("--name", help="Override filename in Drive")
    up.add_argument("--mime", help="Override MIME type")

    dl = sub.add_parser("download", help="Download a single Drive file or all files in a Drive folder")
    dl.add_argument("--token", required=True)
    dl.add_argument("--file-id", help="Drive file ID to download")
    dl.add_argument("--out", help="Destination file path (required with --file-id)")
    dl.add_argument("--folder-id", help="Drive folder ID whose files will be downloaded")
    dl.add_argument("--out-dir", default="work_inputs", help="Destination directory (used with --folder-id)")

    args = ap.parse_args()
    if args.cmd == "check":
        cmd_check(args.token)
    elif args.cmd == "upload":
        cmd_upload(args.token, args.file, args.folder_id, args.update_file_id, args.name, args.mime)
    elif args.cmd == "download":
        cmd_download(args.token, args.file_id, args.out, args.folder_id, args.out_dir)


if __name__ == "__main__":
    main()
