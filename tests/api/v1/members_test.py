"""Manual acceptance checks for the members slice.

Assumes: POST/GET /api/v1/members, fields name/email/phone, unique email -> 409,
MemberOutput.active_loan_count derived (0 before loans), list envelope
{"members", "total", "total_pages"} (Anshul design 2026-12-16).
Run the server first, then: uv run python test_members_slice_manual.py
Safe to re-run: each run uses fresh unique emails.
"""

import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000/api/v1"
stamp = int(time.time())
failures = 0


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw) if raw else None
        except json.JSONDecodeError:
            return e.code, raw


def check(name, condition, detail=""):
    global failures
    print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    if not condition:
        failures += 1


def main():
    email1 = f"asha-{stamp}@example.com"
    email2 = f"ravi-{stamp}@example.com"

    status, body = call("POST", "/members", {"name": "Asha", "email": email1, "phone": "9876543210"})
    check("POST /members -> 201", status == 201, f"got {status}: {body}")
    member_id = body.get("member_id") or body.get("id") if isinstance(body, dict) else None
    check("created member has an id", member_id is not None, f"body: {body}")
    if member_id is None:
        print("Cannot continue without a created member id.")
        return 2
    check("books_borrowed starts at 0", body.get("books_borrowed", body.get("active_loan_count")) == 0, f"body: {body}")

    status, body = call("POST", "/members", {"name": "Asha Again", "email": email1, "phone": "9876543211"})
    check("duplicate email -> 409", status == 409, f"got {status}: {body}")

    status, body = call("POST", "/members", {"name": "", "email": email2, "phone": "9876543212"})
    check("blank name -> 422", status == 422, f"got {status}: {body}")

    status, body = call("POST", "/members", {"name": "Ravi", "email": email2, "phone": "9876543213"})
    check("second distinct member -> 201", status == 201, f"got {status}: {body}")

    status, body = call("GET", f"/members/{member_id}")
    check("GET /members/{id} -> 200", status == 200, f"got {status}: {body}")
    check("fetched member email matches", isinstance(body, dict) and body.get("email") == email1, f"body: {body}")

    status, body = call("GET", "/members/999999")
    check("missing member -> 404", status == 404, f"got {status}: {body}")

    status, body = call("GET", "/members/abc")
    check("non-integer member id -> 422", status == 422, f"got {status}: {body}")

    status, body = call("GET", "/members?page=1&limit=10")
    check("GET /members -> 200", status == 200, f"got {status}: {body}")
    members = body.get("members") if isinstance(body, dict) else None
    check("envelope has members list", isinstance(members, list), f"body: {body}")
    check("envelope total >= 2", isinstance(body, dict) and body.get("total", 0) >= 2, f"body: {body}")
    check("envelope total/total_pages", isinstance(body, dict) and isinstance(body.get("total"), int) and isinstance(body.get("total_pages"), int), f"body: {body}")
    check("created member is listed", isinstance(members, list) and any((m.get("member_id") or m.get("id")) == member_id for m in members if isinstance(m, dict)), f"body: {body}")

    status, body = call("GET", "/members?page=1&limit=1")
    check("limit=1 returns one member", status == 200 and isinstance(body, dict) and len(body.get("members", [])) == 1, f"got {status}: {body}")

    status, body = call("GET", "/members?page=9999&limit=10")
    check("page past end -> 200 empty", status == 200 and isinstance(body, dict) and body.get("members") == [], f"got {status}: {body}")

    status, body = call("GET", "/members?page=0&limit=10")
    check("page=0 -> 422", status == 422, f"got {status}: {body}")

    status, body = call("GET", "/members?page=1&limit=0")
    check("limit=0 -> 422", status == 422, f"got {status}: {body}")

    print("ALL GREEN" if failures == 0 else f"{failures} FAILURE(S)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except urllib.error.URLError as e:
        print(f"Could not reach server at {BASE}: {e}")
        print("Start it first: uv run uvicorn libraryloanapi.main:app --reload")
        sys.exit(2)