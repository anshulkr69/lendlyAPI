from src.libraryloanapi.holds import repository as repo
from src.libraryloanapi.holds.schema import HoldInput, HoldOutput, HoldStatus

from src.libraryloanapi.exceptions import NotFoundError, ConflictError
from src.libraryloanapi.books import service as book_service
from src.libraryloanapi.books import repository as book_repo
from src.libraryloanapi.members import repository as member_repo
from src.libraryloanapi.loans import repository as loan_repo

import datetime


def _to_hold_output(hold_record: repo.HoldRecord):
    queue_position = 1 if hold_record.status == HoldStatus.QUEUED else None     
    holds_for_book = repo.get_holds_by_book(hold_record.book_id)
    for hold in holds_for_book:
        if hold.status== HoldStatus.QUEUED and hold.placed_at < hold_record.placed_at and hold.member_id != hold_record.member_id:
            queue_position += 1
            
    return HoldOutput(
        hold_id=hold_record.hold_id,
        member_id=hold_record.member_id,
        book_id=hold_record.book_id,
        copy_id=hold_record.copy_id,
        queue_position=queue_position,
        placed_at=hold_record.placed_at,
        status=hold_record.status,
        ready_at=hold_record.ready_at,
        expires_at=hold_record.ready_at + datetime.timedelta(days=2) if hold_record.ready_at else None
    )

def create_hold(hold_input: HoldInput):
    
    #  Check if the book and member exist
    if book_repo.get_book(hold_input.book_id) is None:
        raise NotFoundError(f"Book with ID {hold_input.book_id} not found.")
    if member_repo.get_member(hold_input.member_id) is None:
        raise NotFoundError(f"Member with ID {hold_input.member_id} not found.")
    
    # Check if the hold already exists for the same member and book
    _member_holds = repo.get_holds_by_member(hold_input.member_id)
    for hold in _member_holds:
        if hold.book_id == hold_input.book_id and hold.status in [HoldStatus.QUEUED, HoldStatus.READY]:
            raise ConflictError(f"Member with ID {hold_input.member_id} already has an active hold for book with ID {hold_input.book_id}.")

    # Check if there are available copies of the book
    available_copies = book_service.check_for_available_copies([copy.id for copy in book_repo.list_copies(hold_input.book_id)])
    if available_copies:
        status = HoldStatus.READY
        ready_at = datetime.datetime.now()
    else:
        status = HoldStatus.QUEUED
        ready_at = None

    hold = repo.add_hold(
        member_id=hold_input.member_id,
        book_id=hold_input.book_id,
        copy_id=available_copies[0] if status == HoldStatus.READY else None,
        status=status,
        placed_at=datetime.datetime.now(),
        ready_at=ready_at
    )

    return _to_hold_output(hold)

def promote_hold_queue(book_id: int, copy_id: int):
    next_hold = repo.get_next_hold_in_queue(book_id)
    # Update the next hold to ready
    if next_hold:
        repo.update_hold_to_ready(next_hold.hold_id, copy_id, datetime.datetime.now())

def get_hold(hold_id: int):
    hold_record = repo.get_hold(hold_id)
    if not hold_record:
        raise NotFoundError(f"Hold with ID {hold_id} not found.")
    return _to_hold_output(hold_record)

def list_holds(skip: int, limit: int):
    hold_records = repo.get_holds(skip, skip + limit)
    return [_to_hold_output(hold) for hold in hold_records]

def get_ready_reservation(member_id: int, book_id: int):
    holds = repo.get_holds_by_member(member_id)
    for hold in holds:
        if hold.book_id == book_id and hold.status == HoldStatus.READY:
            if datetime.datetime.now() - hold.ready_at <= datetime.timedelta(days=2):
                repo.update_hold_status(hold.hold_id, HoldStatus.FULFILLED)
                return hold.copy_id
            else:
                repo.update_hold_status(hold.hold_id, HoldStatus.EXPIRED)

    return None

def cancel_hold(hold_id: int):
    hold_record = repo.get_hold(hold_id)
    if not hold_record:
        raise NotFoundError(f"Hold with ID {hold_id} not found.")
    if hold_record.status in [HoldStatus.CANCELED, HoldStatus.FULFILLED, HoldStatus.EXPIRED]:
        raise ConflictError(f"Hold with ID {hold_id} cannot be canceled as it is already {hold_record.status}.")

    repo.update_hold_status(hold_id, HoldStatus.CANCELED)

    if hold_record.status == HoldStatus.READY:
            promote_hold_queue(hold_record.book_id, hold_record.copy_id)
    
    return _to_hold_output(repo.get_hold(hold_id))

def get_holds_by_member(member_id: int):
    if member_repo.get_member(member_id) is None:
        raise NotFoundError(f"Member with ID {member_id} not found.")
    return [_to_hold_output(hold) for hold in repo.get_holds_by_member(member_id)]

def count_holds():
    return repo.count_holds()