"""Loans slice acceptance test (stdlib only).

Updated 2026-12-21 to his actual schema field names
(issue_date / due_date / return_date, loan_id).
Assumes the loans design proposed 2026-12-16:
  POST /api/v1/loans {member_id, book_id} -> 201
  POST /api/v1/loans/{loan_id}/return     -> 200
  GET  /api/v1/loans/{loan_id}            -> 200
  GET  /api/v1/loans?member_id=...        -> {loans, total, total_pages}
  14-day loan period, max 3 active loans per member (4th -> 422),
  no available copy -> 409, double return -> 409,
  unknown member/book -> 404.
Also checks the derived values loans make real:
  book available_copies, member books_borrowed, and (added 2026-12-22)
  GET /books/{id}/copies?available_only=true -- empty while the only copy
  is borrowed, one copy again after return. The earlier 23 checks would
  have passed even with the copy.status AttributeError still in
  books list_copies, because nothing called available_only.

Run: server in terminal 1, then `uv run python test_loans_slice_manual.py`
"""
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

BASE = "http://127.0.0.1:8000/api/v1"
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


def loan_id_of(body):
    if isinstance(body, dict):
        return body.get("loan_id", body.get("id"))
    return None


def copies_of(body):
    """Copies list, tolerating a bare list or an envelope dict."""
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for key in ("copies", "items"):
            if isinstance(body.get(key), list):
                return body[key]
    return None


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
        "title": f"Loans Test {tag} {stamp}",
        "author": "Test Author",
        "publisher": "Test Publisher",
        "publishing_year": 2020,
        "isbn": f"978{stamp % 10_000_000:07d}",
        "genre": ["test"],
    })
    assert status == 201, f"setup book {tag} failed: {status} {body}"
    book_id = body["id"]
    status, body = call("POST", f"/books/{book_id}/copies", {"count": copies})
    assert status in (200, 201), f"setup copies {tag} failed: {status} {body}"
    return book_id


try:
    member_id = make_member("Asha")
    other_id = make_member("Ravi")
    book_id = make_book("Single", copies=1)
except (AssertionError, urllib.error.URLError) as e:
    print(f"SETUP FAILED: {e}")
    print("Is the server running? uv run uvicorn libraryloanapi.main:app --reload")
    sys.exit(2)

# Borrow the only copy
status, loan = call("POST", "/loans", {"member_id": member_id, "book_id": book_id})
check("POST /loans -> 201", status == 201, f"got {status}: {loan}")
loan_id = loan_id_of(loan)
check("loan has an id", loan_id is not None, f"body: {loan}")
check("loan status is active",
      isinstance(loan, dict) and loan.get("status") == "active", f"body: {loan}")
check("loan names the member and book",
      isinstance(loan, dict) and loan.get("member_id") == member_id
      and loan.get("book_id") == book_id, f"body: {loan}")
check("server picked a copy",
      isinstance(loan, dict) and loan.get("copy_id") is not None, f"body: {loan}")
try:
    # His schema (2026-12-21) names these issue_date / due_date.
    issued_raw = loan.get("issue_date", loan.get("issued_at"))
    due_raw = loan.get("due_date", loan.get("due_at"))
    issued = datetime.fromisoformat(str(issued_raw).replace("Z", "+00:00"))
    due = datetime.fromisoformat(str(due_raw).replace("Z", "+00:00"))
    days = (due - issued).days
    check("due date is about 14 days after issue", 13 <= days <= 15,
          f"issued {issued_raw}, due {due_raw}")
except Exception as e:
    check("due date is about 14 days after issue", False, f"{e}; body: {loan}")

# Derived values move
status, book = call("GET", f"/books/{book_id}")
check("available_copies drops to 0",
      status == 200 and book.get("available_copies") == 0
      and book.get("total_copies") == 1, f"got {status}: {book}")
status, member = call("GET", f"/members/{member_id}")
check("books_borrowed rises to 1",
      status == 200 and member.get("books_borrowed") == 1,
      f"got {status}: {member}")
status, body = call("GET", f"/books/{book_id}/copies?available_only=true")
copies = copies_of(body)
check("available_only=true is empty while the only copy is borrowed",
      status == 200 and copies == [], f"got {status}: {body}")

# No copies left -> 409 for someone else
status, body = call("POST", "/loans", {"member_id": other_id, "book_id": book_id})
check("borrow with no copies available -> 409", status == 409,
      f"got {status}: {body}")

# Unknown member / book -> 404
status, body = call("POST", "/loans", {"member_id": 999999, "book_id": book_id})
check("borrow for unknown member -> 404", status == 404, f"got {status}: {body}")
status, body = call("POST", "/loans", {"member_id": member_id, "book_id": 999999})
check("borrow unknown book -> 404", status == 404, f"got {status}: {body}")

# Return restores everything
status, body = call("POST", f"/loans/{loan_id}/return")
check("POST /loans/{id}/return -> 200, status returned",
      status == 200 and isinstance(body, dict) and body.get("status") == "returned",
      f"got {status}: {body}")
status, book = call("GET", f"/books/{book_id}")
check("available_copies back to 1 after return",
      status == 200 and book.get("available_copies") == 1, f"got {status}: {book}")
status, member = call("GET", f"/members/{member_id}")
check("books_borrowed back to 0 after return",
      status == 200 and member.get("books_borrowed") == 0, f"got {status}: {member}")
status, body = call("GET", f"/books/{book_id}/copies?available_only=true")
copies = copies_of(body)
check("available_only=true lists the copy again after return",
      status == 200 and isinstance(copies, list) and len(copies) == 1,
      f"got {status}: {body}")

status, body = call("POST", f"/loans/{loan_id}/return")
check("double return -> 409", status == 409, f"got {status}: {body}")

# Borrow again, then hit the 3-loan limit
status, loan2 = call("POST", "/loans", {"member_id": member_id, "book_id": book_id})
check("borrow again after return -> 201", status == 201, f"got {status}: {loan2}")
extra_books = [make_book(f"Extra{i}", copies=1) for i in range(3)]
for i, extra in enumerate(extra_books[:2]):
    status, body = call("POST", "/loans", {"member_id": member_id, "book_id": extra})
    check(f"borrow #{i + 2} within limit -> 201", status == 201,
          f"got {status}: {body}")
status, body = call("POST", "/loans",
                    {"member_id": member_id, "book_id": extra_books[2]})
check("4th active loan -> 422 (limit is 3)", status == 422,
      f"got {status}: {body}")

# Read endpoints
status, body = call("GET", f"/loans/{loan_id_of(loan2)}")
check("GET /loans/{id} -> 200 active",
      status == 200 and isinstance(body, dict) and body.get("status") == "active",
      f"got {status}: {body}")
status, body = call("GET", "/loans/999999")
check("GET unknown loan -> 404", status == 404, f"got {status}: {body}")
status, body = call("GET", "/loans/abc")
check("GET /loans/abc -> 422", status == 422, f"got {status}: {body}")
status, body = call("GET", f"/loans?member_id={member_id}")
loans_list = body.get("loans") if isinstance(body, dict) else None
check("GET /loans?member_id= lists member's loans with envelope",
      status == 200 and isinstance(loans_list, list) and len(loans_list) >= 3
      and body.get("total", 0) >= 4 and "total_pages" in body,
      f"got {status}: {body}")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)