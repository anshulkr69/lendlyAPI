# lendlyAPI

I built this to learn backend properly, not just make CRUD endpoints work.
It's a library lending API in FastAPI: books, copies, members, loans, and
holds. It not only manages loans but also maintains a queue/reservation system.

> **Status:** V1 is done and works end to end. Storage is in-memory right
> now, so everything resets when the server restarts. Postgres, JWT auth,
> and deployment come in further versions.

## What it does

- **Books and copies:** a book is the title (Dune), a copy is one physical
  item on a shelf. The copy availability is not stored but derived. That
  gets worked out on every request from active loans and ready
  holds.
- **Members:** sign up with a unique email. Borrowed count also
  comes from member's active loans. There's no counter field anywhere.
- **Loans:** If user asks to loan a book, server decides which free copy to give and stamps the date itself.  The copy is only loaned to the user if all the pre-decided rules are abided to. If a copy is reserved for someone's hold,
  a walk-in can't take it.
- **Holds:** if a copy is free, placing a hold reserves it for you right
  away. If nothing is free, you join the queue. When a copy comes back,
  the first person in line gets it reserved. Queue position isn't stored
  either, it's just the order people placed their holds in.

Here's the whole thing working together:

1. Ravi borrows the only copy of Dune.
2. Meera and Arjun both place holds. Meera is first, Arjun is second.
3. Ravi returns the book. Meera gets promoted, so the copy is reserved
   for her now.
4. Someone else walks in and tries to borrow Dune. They get a 409. The
   copy is sitting right there on the shelf, but it's spoken for.
5. Meera borrows it. Her hold is done, Arjun moves up to first.

## How it's built

Every feature gets its own package: `books/`, `members/`, `loans/`,
`holds/`. Inside each one, the same three layers:

```
 router       HTTP only: paths, status codes, response shape
    │
 service      all the rules. No FastAPI imports in here.
    │
 repository   storage only. Returns None when something doesn't exist
              and lets the service decide what that means.
```

Everything sits under `/api/v1`.

## Decisions I made, and why

**Availability is derived, never stored.** This was the first real
decision. If I stored an "available" flag on each copy, every loan,
return, hold, cancel, and expiry would have to remember to flip it. Any missing flip implies stale value - no error, no crash, just wrong data that nobody
notices for weeks. Loans and holds are the actual facts, so availability
is derived fresh each time. It can't drift because there's
nothing to drift from.

**Dependencies point one way.** Loans and holds ask the books service
whether a copy is free. Books never calls back into them. When books
needs something from loans or holds, it reads plain copy-id facts from
their repositories through small finder functions (which keeps each
module's internal structure private). It also means no circular imports,
so I never needed lazy imports to untangle anything, and any module
could be pulled out into its own service later if it ever had to be.

**Dumb facts vs meaning.** Reading plain facts from another module's
repository is fine, even with filtering or sorting applied. But anything
with meaning, like "is this copy free" or "is it reserved", has to go
through the service that owns it. The repository doesn't get to decide
what its data means.

**Hold status is stored, queue position is not.** Status records things
that already happened: ready, fulfilled, expired, canceled. You can't
recompute those later from other fields. Queue position is just
ordering with respect to time of placing the hold, so it's derived every time.

**One deliberate inconsistency.** When new copies of a book are added,
the hold queue gets promoted immediately, and that call happens in the
books router. Normally routers only talk to their own service. The
cleaner option was lazy promotion, where the queue advances the next
time someone touches it. The problem: a new hold or loan request could see the new copy as free and grab it ahead of someone who'd been waiting. So,
fairness won over my own layering rule, in exactly one place.

**Errors mean specific things.** 404 means it doesn't exist. 409 means
it exists but the state says no: duplicate email, no free copy, returning
a loan twice. 422 means your request broke a rule. Services raise plain
domain errors and `main.py` turns them into status codes in one place.

**Output schemas only check shape.** Types and presence, nothing else.
Value rules like lengths and ranges live on the input schemas. That way
weird stored data can never turn a simple read into a 500.

## Known limitations

Two loan requests for the last copy at the exact same moment can both
pass the availability check before either one creates its loan. I tested
this with 8 simultaneous requests over 50 rounds and it never fired,
because in-memory dict operations are too fast and the window is tiny.
But correct-by-luck isn't correct. Once Postgres is in, every check
becomes a network round-trip and the window gets huge. The fix there is
a transaction with `SELECT ... FOR UPDATE` so the second request waits,
plus a unique index allowing only one active loan per copy as a backstop.

Hold expiry is lazy. An expired ready hold only gets cleaned up when
something touches that book's holds or loans. Nobody can see wrong
state, because touching it fixes it first. But the next person in queue
only gets promoted when that touch happens, not when the pickup window
actually ends. If nobody touches the book for four days, the copy sits
reserved for someone who already lost it, and the next person loses
those four days. The answers are always correct. The fairness isn't
there yet. A scheduled sweep that expires and promotes on time fixes
that, and the lazy check stays underneath so correctness never depends
on a background job actually running.

## Run it

You need Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn src.libraryloanapi.main:app --reload
```

Then open `http://127.0.0.1:8000/docs` and poke at the endpoints there.

## Next

- [ ] Sorting and the remaining list filters
- [ ] Postgres. Only the repository layer should have to change.
- [ ] JWT auth. Requests carry `member_id` explicitly until then.
- [ ] A scheduled expiry sweep for holds, plus notifications
- [ ] Redis, Docker, deployment