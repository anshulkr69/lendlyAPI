"""Holds slice acceptance test (stdlib only) — synced to Anshul's design,
26 Dec 2026 (lendlyAPI).

His design, as implemented and confirmed 25 Dec night:
  POST /api/v1/holds {member_id, book_id}
      copy free  -> 201, status ready, copy reserved immediately
      no copy    -> 201, status queued, queue_position 1-based
      holding a book you currently have on loan is allowed (queues)
      duplicate active hold -> 409; unknown member/book -> 404
  POST /api/v1/holds/{hold_id}/cancel   -> cancel, status canceled
  GET  /api/v1/holds/{hold_id}          -> 200
  GET  /api/v1/holds/member/{member_id} -> that member's holds
Return promotes first queued hold to ready and reserves the copy;
the ready holder borrowing fulfils the hold; cancelling a ready hold
promotes the next in queue or frees the copy. Adding copies while
someone queues must promote the queue BEFORE anyone new can reserve
or borrow the new copy (no queue-jumping).

Each story uses its own book so a failure in one cannot pollute the
next. Expiry is NOT tested (pickup window is days); prove lazy expiry
in the REPL by backdating ready_at.

Run: server in terminal 1, then `uv run python test_holds_slice_manual.py`
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("LENDLY_BASE", "http://127.0.0.1:8000/api/v1")
stamp = int(time.time())
passed = failed = 0


def call(method, path, body=None):
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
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
    global passed, failed
    if condition:
        passed += 1
        print(f"[PASS] {name}")
    else:
        failed += 1
        print(f"[FAIL] {name} -- {detail}")


def hold_id_of(body):
    return body.get("hold_id", body.get("id")) if isinstance(body, dict) else None


def make_member(tag):
    status, body = call("POST", "/members", {
        "name": tag,
        "email": f"{tag.lower()}-{stamp}@example.com",
        "phone": "9876543210",
    })
    assert status == 201, f"setup member {tag} failed: {status} {body}"
    return body["member_id"]


def make_book(tag, copies):
    status, body = call("POST", "/books", {
        "title": f"Holds Test {tag} {stamp}",
        "author": "Test Author",
        "publisher": "Test Publisher",
        "publishing_year": 2020,
        "isbn": f"978{(stamp + len(tag)) % 10_000_000:07d}",
        "genre": ["test"],
    })
    assert status == 201, f"setup book {tag} failed: {status} {body}"
    book_id = body["id"]
    status, body = call("POST", f"/books/{book_id}/copies", {"count": copies})
    assert status in (200, 201), f"setup copies {tag} failed: {status} {body}"
    return book_id


def available(book_id):
    status, book = call("GET", f"/books/{book_id}")
    return book.get("available_copies") if status == 200 else None


try:
    asha = make_member("Asha")
    ravi = make_member("Ravi")
    meera = make_member("Meera")
    kabir = make_member("Kabir")
except (AssertionError, urllib.error.URLError) as e:
    print(f"SETUP FAILED: {e}")
    print("Is the server running? uv run uvicorn libraryloanapi.main:app --reload")
    sys.exit(2)

# --- Story A: queue while the only copy is out -------------------------
book_a = make_book("Queue", copies=1)
status, loan = call("POST", "/loans", {"member_id": asha, "book_id": book_a})
assert status == 201, f"setup loan A failed: {status} {loan}"
loan_a = loan["loan_id"]

status, hold1 = call("POST", "/holds", {"member_id": ravi, "book_id": book_a})
check("hold while copy out -> 201 queued, position 1",
      status == 201 and hold1.get("status") == "queued"
      and hold1.get("queue_position") == 1, f"got {status}: {hold1}")
hold1_id = hold_id_of(hold1)
check("queued hold has no copy yet",
      hold1.get("copy_id") is None, f"body: {hold1}")
status, hold2 = call("POST", "/holds", {"member_id": meera, "book_id": book_a})
check("second hold -> 201 queued, position 2",
      status == 201 and hold2.get("status") == "queued"
      and hold2.get("queue_position") == 2, f"got {status}: {hold2}")
hold2_id = hold_id_of(hold2)
status, body = call("POST", "/holds", {"member_id": ravi, "book_id": book_a})
check("duplicate active hold -> 409", status == 409, f"got {status}: {body}")
status, body = call("POST", "/holds", {"member_id": 999999, "book_id": book_a})
check("hold for unknown member -> 404", status == 404, f"got {status}: {body}")
status, body = call("POST", "/holds", {"member_id": ravi, "book_id": 999999})
check("hold on unknown book -> 404", status == 404, f"got {status}: {body}")

status, body = call("POST", f"/loans/{loan_a}/return")
check("return the only copy -> 200", status == 200, f"got {status}: {body}")
status, body = call("GET", f"/holds/{hold1_id}")
check("first hold ready with copy reserved after return",
      status == 200 and body.get("status") == "ready"
      and body.get("copy_id") is not None, f"got {status}: {body}")
check("ready hold shows ready_at and expires_at",
      body.get("ready_at") is not None and body.get("expires_at") is not None,
      f"body: {body}")
check("available_copies 0 while copy reserved", available(book_a) == 0,
      f"available: {available(book_a)}")
status, body = call("POST", "/loans", {"member_id": meera, "book_id": book_a})
check("walk-in borrow of reserved copy -> 409", status == 409,
      f"got {status}: {body}")
status, body = call("GET", f"/holds/{hold2_id}")
check("second hold still queued, now position 1",
      body.get("status") == "queued" and body.get("queue_position") == 1,
      f"got {status}: {body}")

status, loan2 = call("POST", "/loans", {"member_id": ravi, "book_id": book_a})
check("ready holder borrows reserved copy -> 201", status == 201,
      f"got {status}: {loan2}")
status, body = call("GET", f"/holds/{hold1_id}")
check("hold fulfilled after holder borrows",
      body.get("status") == "fulfilled", f"got {status}: {body}")
status, body = call("POST", f"/loans/{loan2['loan_id']}/return")
check("second return -> 200", status == 200, f"got {status}: {body}")
status, body = call("GET", f"/holds/{hold2_id}")
check("second hold promoted to ready",
      body.get("status") == "ready" and body.get("copy_id") is not None,
      f"got {status}: {body}")
status, body = call("POST", f"/holds/{hold2_id}/cancel")
check("cancel ready hold (POST /holds/{id}/cancel) -> 200 canceled",
      status == 200 and body.get("status") == "canceled",
      f"got {status}: {body}")
check("available_copies back to 1 after cancel, queue empty",
      available(book_a) == 1, f"available: {available(book_a)}")
status, body = call("POST", f"/holds/{hold2_id}/cancel")
check("double cancel -> 409", status == 409, f"got {status}: {body}")

# --- Story B: hold on a free copy reserves it immediately --------------
book_b = make_book("Free", copies=1)
status, hold_b = call("POST", "/holds", {"member_id": ravi, "book_id": book_b})
check("hold while copy available -> 201 ready, copy reserved",
      status == 201 and hold_b.get("status") == "ready"
      and hold_b.get("copy_id") is not None, f"got {status}: {hold_b}")
hold_b_id = hold_id_of(hold_b)
check("available_copies 0 after immediate reservation",
      available(book_b) == 0, f"available: {available(book_b)}")
status, body = call("POST", "/loans", {"member_id": kabir, "book_id": book_b})
check("someone else borrowing the reserved copy -> 409", status == 409,
      f"got {status}: {body}")
status, hold_b2 = call("POST", "/holds", {"member_id": kabir, "book_id": book_b})
check("hold behind a reservation -> 201 queued, position 1",
      status == 201 and hold_b2.get("status") == "queued"
      and hold_b2.get("queue_position") == 1, f"got {status}: {hold_b2}")
status, loan_b = call("POST", "/loans", {"member_id": ravi, "book_id": book_b})
check("reserver borrows -> 201", status == 201, f"got {status}: {loan_b}")
status, body = call("GET", f"/holds/{hold_b_id}")
check("immediate-reservation hold fulfilled on borrow",
      body.get("status") == "fulfilled", f"got {status}: {body}")
status, body = call("POST", f"/loans/{loan_b['loan_id']}/return")
check("return -> 200", status == 200, f"got {status}: {body}")
status, body = call("GET", f"/holds/{hold_id_of(hold_b2)}")
check("queued hold behind reservation promoted on return",
      body.get("status") == "ready" and body.get("copy_id") is not None,
      f"got {status}: {body}")

# --- Story C: holding a book you have on loan queues a re-borrow -------
book_c = make_book("Reloan", copies=1)
status, loan_c = call("POST", "/loans", {"member_id": asha, "book_id": book_c})
assert status == 201, f"setup loan C failed: {status} {loan_c}"
status, hold_c = call("POST", "/holds", {"member_id": asha, "book_id": book_c})
check("hold on book you have on loan -> 201 queued",
      status == 201 and hold_c.get("status") == "queued",
      f"got {status}: {hold_c}")
status, body = call("POST", f"/loans/{loan_c['loan_id']}/return")
check("return -> 200", status == 200, f"got {status}: {body}")
status, body = call("GET", f"/holds/{hold_id_of(hold_c)}")
check("own hold ready after returning the book",
      body.get("status") == "ready" and body.get("copy_id") is not None,
      f"got {status}: {body}")
status, loan_c2 = call("POST", "/loans", {"member_id": asha, "book_id": book_c})
check("re-borrow via own hold -> 201", status == 201,
      f"got {status}: {loan_c2}")
status, body = call("GET", f"/holds/{hold_id_of(hold_c)}")
check("own hold fulfilled after re-borrow",
      body.get("status") == "fulfilled", f"got {status}: {body}")

# --- Story D: new copies serve the queue first, nobody jumps it --------
book_d = make_book("Newcopy", copies=1)
status, loan_d = call("POST", "/loans", {"member_id": asha, "book_id": book_d})
assert status == 201, f"setup loan D failed: {status} {loan_d}"
status, hold_d = call("POST", "/holds", {"member_id": ravi, "book_id": book_d})
check("queue while copy out -> 201 queued",
      status == 201 and hold_d.get("status") == "queued",
      f"got {status}: {hold_d}")
status, body = call("POST", f"/books/{book_d}/copies", {"count": 1})
check("add a copy while someone queues -> 200/201",
      status in (200, 201), f"got {status}: {body}")
status, body = call("GET", f"/holds/{hold_id_of(hold_d)}")
check("queued hold promoted to ready by the new copy",
      body.get("status") == "ready" and body.get("copy_id") is not None,
      f"got {status}: {body}")
check("available_copies 0 (one loaned, one reserved)",
      available(book_d) == 0, f"available: {available(book_d)}")
status, hold_d2 = call("POST", "/holds", {"member_id": meera, "book_id": book_d})
check("new hold after add-copy queues behind, does not jump to ready",
      status == 201 and hold_d2.get("status") == "queued",
      f"got {status}: {hold_d2}")
status, body = call("POST", "/loans", {"member_id": kabir, "book_id": book_d})
check("walk-in cannot borrow the new copy ahead of the queue -> 409",
      status == 409, f"got {status}: {body}")

# --- Reads --------------------------------------------------------------
status, body = call("GET", f"/holds/member/{ravi}")
if isinstance(body, dict):
    holds_list = body.get("holds") or body.get("items") or []
else:
    holds_list = body if isinstance(body, list) else []
check("GET /holds/member/{id} lists only that member's holds",
      status == 200 and len(holds_list) >= 3
      and all(h.get("member_id") == ravi for h in holds_list),
      f"got {status}: {body}")
status, body = call("GET", "/holds/999999")
check("GET unknown hold -> 404", status == 404, f"got {status}: {body}")
status, body = call("GET", "/holds/abc")
check("GET /holds/abc -> 422", status == 422, f"got {status}: {body}")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)