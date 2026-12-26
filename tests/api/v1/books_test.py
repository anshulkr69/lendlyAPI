"""Manual acceptance check for the libraryLoanAPI books slice (first slice).

Stdlib only -- no requests/httpx needed.

Usage:
    # terminal 1: start your server
    uv run uvicorn libraryloanapi.main:app --reload
    # terminal 2:
    python test_books_slice_manual.py

Override the base URL with LIBRARY_API_BASE if your server is elsewhere,
e.g. LIBRARY_API_BASE=http://127.0.0.1:8001 python test_books_slice_manual.py

What this proves (the checks fixed in Library_Loan_API_Build_Brief.md,
including the 2026-12-12 decision to drop the availability endpoint):
  - POST /api/v1/books creates a book (201) whose BookOut carries derived
    total_copies / available_copies, both 0 before any copies exist
  - POST /api/v1/books/{id}/copies {"count": 2} creates two distinct copies,
    each reporting derived status "available"
  - GET /api/v1/books/{id} then reports total_copies: 2, available_copies: 2
  - GET /api/v1/books lists the new book
  - unknown book id -> 404 (GET book, and POST copies to it)
  - blank title -> 422, copies count 0 -> 422
  - GET /api/v1/books/{id}/availability -> 404 (endpoint deliberately dropped;
    BookOut.available_copies carries that answer)

It does not test PATCH /books/{id} (not in the first slice) or anything in
members/loans/holds. Safe to re-run: each run creates a fresh book, so the
counts it asserts are per-book, not global. Note --reload wipes in-memory
data on every code save; don't save code mid-run.
"""

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("LIBRARY_API_BASE", "http://127.0.0.1:8000").rstrip("/")

results = []


def call(method, path, payload=None):
    """Return (status, parsed_json_or_None). Never raises on HTTP errors."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read().decode()
            return resp.status, (json.loads(body) if body else None)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, (json.loads(body) if body else None)
        except json.JSONDecodeError:
            return e.code, None


def check(name, condition, detail=""):
    results.append((name, bool(condition)))
    mark = "PASS" if condition else "FAIL"
    line = f"[{mark}] {name}"
    if detail and not condition:
        line += f" -- {detail}"
    print(line)


def book_id_of(book):
    if isinstance(book, dict):
        return book.get("id", book.get("book_id"))
    return None


def items_of(payload):
    """Accept a bare list or an envelope {"items": [...]} / {"books": [...]}."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("items", "books"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return None


def main():
    # 0. Server reachable at all?
    try:
        call("GET", "/api/v1/books")
    except OSError as e:
        print(f"Cannot reach {BASE} ({e}).")
        print("Start the server first: uv run uvicorn libraryloanapi.main:app --reload")
        return 2

    # 1. Create a book.
    status, book = call(
        "POST",
        "/api/v1/books",
        {
            "title": "The Design of Everyday Things",
            "author": "Don Norman",
            "publisher": "Basic Books",
            "publishing_year": 2013,
            "isbn": "9780465050659",
            "genre": ["design"],
        },
    )
    check("POST /books -> 201", status == 201, f"got {status}: {book}")
    bid = book_id_of(book)
    check("created book has an id", bid is not None, f"body: {book}")
    if bid is None:
        print("\nNo book id -- cannot continue. Fix creation first.")
        return 1
    check(
        "new book reports total_copies 0 / available_copies 0",
        isinstance(book, dict)
        and book.get("total_copies") == 0
        and book.get("available_copies") == 0,
        f"body: {book}",
    )

    # 2. Add two copies (count only in the body; book id lives in the path).
    status, _ = call("POST", f"/api/v1/books/{bid}/copies", {"count": 2})
    check("POST /books/{id}/copies {count: 2} -> 201", status == 201, f"got {status}")

    # 3. Copies list: two distinct copies, derived status available.
    status, payload = call("GET", f"/api/v1/books/{bid}/copies")
    copies = items_of(payload)
    check("GET /books/{id}/copies -> 200 with a list", status == 200 and copies is not None,
          f"got {status}: {payload}")
    if copies is not None:
        check("exactly 2 copies exist", len(copies) == 2, f"got {len(copies)}: {copies}")
        ids = [c.get("id", c.get("copy_id")) for c in copies if isinstance(c, dict)]
        check("copy ids are distinct", len(set(ids)) == len(ids) == 2, f"ids: {ids}")
        check(
            'every copy reports derived status "available"',
            all(isinstance(c, dict) and c.get("status") == "available" for c in copies),
            f"copies: {copies}",
        )

    # 4. Derived counts on the book itself.
    status, book = call("GET", f"/api/v1/books/{bid}")
    check("GET /books/{id} -> 200", status == 200, f"got {status}: {book}")
    check(
        "book now reports total_copies 2 / available_copies 2",
        isinstance(book, dict)
        and book.get("total_copies") == 2
        and book.get("available_copies") == 2,
        f"body: {book}",
    )

    # 5. List contains the book.
    status, payload = call("GET", "/api/v1/books")
    books = items_of(payload)
    check(
        "GET /books lists the created book",
        status == 200
        and books is not None
        and any(book_id_of(b) == bid for b in books),
        f"got {status}: {payload}",
    )

    # 6. Unknown ids -> 404 via domain error, not a crash.
    status, _ = call("GET", "/api/v1/books/999999")
    check("GET unknown book id -> 404", status == 404, f"got {status}")
    status, _ = call("POST", "/api/v1/books/999999/copies", {"count": 1})
    check("POST copies to unknown book -> 404", status == 404, f"got {status}")

    # 7. Input validation bites.
    status, _ = call(
        "POST",
        "/api/v1/books",
        {"title": "   ", "author": "X", "publisher": "Y", "publishing_year": 2020},
    )
    check("blank title -> 422", status == 422, f"got {status}")
    status, _ = call("POST", f"/api/v1/books/{bid}/copies", {"count": 0})
    check("copies count 0 -> 422", status == 422, f"got {status}")

    # 8. The dropped endpoint stays dropped.
    status, _ = call("GET", f"/api/v1/books/{bid}/availability")
    check(
        "GET /books/{id}/availability -> 404 (dropped by decision)",
        status == 404,
        f"got {status}",
    )

    passed = sum(1 for _, ok in results if ok)
    print(f"\n{passed}/{len(results)} checks passed.")
    if passed == len(results):
        print("Books slice green -- this shape is now the template for members/.")
        return 0
    print("Not green yet. The first FAIL above is where to look; later FAILs may cascade from it.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
