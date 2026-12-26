from dataclasses import dataclass
import datetime

@dataclass
class HoldRecord:
    hold_id: int
    member_id: int
    book_id: int
    copy_id: int | None
    status: str
    placed_at: datetime.datetime
    ready_at: datetime.datetime | None

next_hold_id = 1
_hold_db: dict[int, HoldRecord] = {}


def add_hold(member_id, book_id, copy_id, status, placed_at, ready_at):
    global next_hold_id

    hold = HoldRecord(
        hold_id=next_hold_id,
        member_id=member_id,
        book_id=book_id,
        copy_id=copy_id,
        status=status,
        placed_at=placed_at,
        ready_at=ready_at
    )

    _hold_db[next_hold_id] = hold
    next_hold_id += 1
    return hold

def get_holds(start, end):
    return list(_hold_db.values())[start:end]

def get_hold(hold_id):
    return _hold_db.get(hold_id)

def get_holds_by_book(book_id):
    return [hold for hold in _hold_db.values() if hold.book_id == book_id]

def get_holds_by_member(member_id):
    return [hold for hold in _hold_db.values() if hold.member_id == member_id]

def get_next_hold_in_queue(book_id):
    holds = [hold for hold in _hold_db.values() if hold.book_id == book_id and hold.status == "queued"]
    if not holds:
        return None
    return min(holds, key=lambda h: h.placed_at)

def update_hold_status(hold_id, status):
    _hold_db.get(hold_id).status = status
    # return _hold_db.get(hold_id)

def update_hold_to_ready(hold_id, copy_id, ready_at):
    _hold_db.get(hold_id).ready_at = ready_at
    _hold_db.get(hold_id).copy_id = copy_id
    _hold_db.get(hold_id).status = "ready"
    # return _hold_db.get(hold_id)

def check_availibility_by_copy(copy_ids: list[int]):
    busy_copies = []
    for hold in _hold_db.values():
        if hold.copy_id in copy_ids and hold.status == "ready":
            busy_copies.append(hold.copy_id)
    return [copy_id for copy_id in copy_ids if copy_id not in busy_copies]

def reset():
    global next_hold_id
    next_hold_id = 1
    _hold_db.clear()

def count_holds():
    return len(_hold_db)