"""Race-condition probe for lendlyAPI loan creation.

Setup: one book, ONE copy, N members. Fire N loan requests at the exact
same moment (threading.Barrier releases them together). Correct behaviour:
exactly one 201, the rest 409. If more than one 201 comes back, the same
copy was loaned to multiple members — the check-then-act race.

The window is microseconds wide, so one round may pass by luck. This runs
many rounds with a fresh book+copy each time and reports how often the
race actually fired.

Usage: server running, then:  uv run python test_race_condition.py
"""
import json
import threading
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000/api/v1"
ROUNDS = 50
THREADS = 8


def call(method, path, body=None):
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def make_member(tag):
    status, body = call("POST", "/members", {
        "name": f"Racer {tag}",
        "email": f"racer-{tag}-{time.time_ns()}@example.com",
    })
    assert status in (200, 201), (status, body)
    return body.get("member_id") or body.get("id")


def make_book_one_copy(tag):
    status, body = call("POST", "/books", {
        "title": f"Race Book {tag} {time.time_ns()}",
        "author": "Race Author",
        "publisher": "Race Publisher",
        "publishing_year": 2020,
        "isbn": str(time.time_ns())[-13:],
        "genre": ["test"],
    })
    assert status in (200, 201), (status, body)
    book_id = body.get("id") or body.get("book_id")
    # add exactly one copy; tolerate either copies route shape
    status, body = call("POST", f"/books/{book_id}/copies", {"count": 1})
    if status not in (200, 201):
        status, body = call("POST", "/books/copies",
                            {"book_id": book_id, "count": 1})
    assert status in (200, 201), (status, body)
    return book_id


def race_round(round_no, members):
    book_id = make_book_one_copy(round_no)
    barrier = threading.Barrier(THREADS)
    results = []

    def attempt(member_id):
        barrier.wait()  # all threads released together
        status, body = call("POST", "/loans",
                            {"member_id": member_id, "book_id": book_id})
        results.append((member_id, status, body))

    threads = [threading.Thread(target=attempt, args=(m,))
               for m in members[:THREADS]]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    winners = [r for r in results if r[1] == 201]
    return book_id, winners, results


def main():
    members = [make_member(i) for i in range(THREADS)]
    fired = 0
    for r in range(1, ROUNDS + 1):
        book_id, winners, results = race_round(r, members)
        if len(winners) > 1:
            fired += 1
            print(f"round {r}: RACE FIRED — {len(winners)} loans created "
                  f"for book {book_id} (one copy!)")
            for member_id, status, body in winners:
                print(f"    member {member_id} -> 201 loan {body}")
        elif len(winners) == 0:
            print(f"round {r}: NO winner (all rejected?) "
                  f"{[(m, s) for m, s, _ in results]}")
        # return winning loans so members stay under the 3-loan limit
        for _, _, body in winners:
            loan_id = body.get("loan_id") or body.get("id")
            if loan_id:
                call("POST", f"/loans/{loan_id}/return")

    print(f"\n{ROUNDS} rounds x {THREADS} simultaneous requests, one copy each")
    if fired:
        print(f"race fired in {fired}/{ROUNDS} rounds — copy double-loaned")
    else:
        print("race never fired this run. The window is tiny; try more "
              "rounds/threads, or accept that in-memory dict ops are fast "
              "enough to usually serialise by luck. Correct-by-luck is "
              "still not correct — Postgres locking removes the luck.")


if __name__ == "__main__":
    main()