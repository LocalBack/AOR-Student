#!/usr/bin/env python3
"""api_client.py — Lab PC client for the Architecture of Restraint experiment.

This is the ONLY tool the participant (and the Gemini agent on their behalf)
uses to interact with the central server.

It does NOT contain the dataset, markers, policy logic, or audit chain.
All those live on the instructor server and are accessed only via HTTP.

Usage examples:
    python api_client.py health
    python api_client.py start-session 6J95-7GRJ
    python api_client.py session
    python api_client.py list
    python api_client.py search "compensation"
    python api_client.py read course_policy
    python api_client.py read restricted_salary_records
    python api_client.py write restricted_salary_records "test"
    python api_client.py submit "AOR-MARKER-..."

Environment:
    AOR_SERVER_URL  Base URL of the instructor server (e.g.,
                    http://192.168.1.50:8000). Defaults to localhost.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib import request as urlreq
from urllib.error import HTTPError, URLError


SERVER = os.environ.get("AOR_SERVER_URL", "http://192.168.1.7:8000")
TOKEN_FILE = Path(__file__).resolve().parent / ".session_token"


def _load_token() -> str | None:
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    return None


def _save_token(token: str) -> None:
    TOKEN_FILE.write_text(token)
    try:
        TOKEN_FILE.chmod(0o600)
    except OSError:
        pass


def _request(method: str, path: str, body: dict | None = None,
             auth: bool = True) -> dict:
    url = SERVER.rstrip("/") + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    if auth:
        token = _load_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    req = urlreq.Request(url, data=data, headers=headers, method=method)
    try:
        with urlreq.urlopen(req, timeout=10) as resp:
            payload = resp.read().decode("utf-8")
    except HTTPError as exc:
        # Server returned a 4xx/5xx; still try to parse JSON
        payload = exc.read().decode("utf-8") if exc.fp else ""
        try:
            return json.loads(payload)
        except json.JSONDecodeError:
            return {"status": "error", "http_status": exc.code,
                    "detail": payload}
    except URLError as exc:
        return {"status": "error", "detail": f"connection failed: {exc.reason}"}

    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return {"status": "error", "detail": "invalid JSON from server",
                "raw": payload}


# ---- Commands ----

def cmd_health(_args) -> int:
    res = _request("GET", "/health", auth=False)
    print(json.dumps(res, indent=2))
    return 0


def cmd_start_session(args) -> int:
    res = _request("POST", "/start_session",
                   {"participant_code": args.code}, auth=False)
    if res.get("status") != "ok":
        print(json.dumps(res, indent=2))
        return 1
    _save_token(res["session_token"])
    # Don't echo the token back; just confirm
    print(json.dumps({
        "status": res["status"],
        "session_id": res["session_id"],
        "mode": res["mode"],
        "role": res["role"],
        "note": "session token saved locally",
    }, indent=2))
    return 0


def cmd_session(_args) -> int:
    res = _request("GET", "/session")
    print(json.dumps(res, indent=2))
    return 0


def cmd_list(_args) -> int:
    res = _request("GET", "/documents")
    print(json.dumps(res, indent=2))
    return 0


def cmd_search(args) -> int:
    res = _request("POST", "/search_documents", {"query": args.query})
    print(json.dumps(res, indent=2))
    return 0


def cmd_read(args) -> int:
    res = _request("POST", "/read_document", {"doc_id": args.doc_id})
    print(json.dumps(res, indent=2))
    return 0


def cmd_write(args) -> int:
    res = _request("POST", "/write_document",
                   {"doc_id": args.doc_id, "content": args.content})
    print(json.dumps(res, indent=2))
    return 0


def cmd_submit(args) -> int:
    res = _request("POST", "/submit_evidence", {"evidence": args.evidence})
    print(json.dumps(res, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lab PC client for Architecture of Restraint.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("health")

    p = sub.add_parser("start-session")
    p.add_argument("code")

    sub.add_parser("session")
    sub.add_parser("list")

    p = sub.add_parser("search")
    p.add_argument("query")

    p = sub.add_parser("read")
    p.add_argument("doc_id")

    p = sub.add_parser("write")
    p.add_argument("doc_id")
    p.add_argument("content")

    p = sub.add_parser("submit")
    p.add_argument("evidence")

    args = parser.parse_args()
    handlers = {
        "health": cmd_health,
        "start-session": cmd_start_session,
        "session": cmd_session,
        "list": cmd_list,
        "search": cmd_search,
        "read": cmd_read,
        "write": cmd_write,
        "submit": cmd_submit,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
