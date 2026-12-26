from src.libraryloanapi.loans import repository as repo
from src.libraryloanapi.loans.schema import LoanInput, LoanOutput, LoanStatus

from src.libraryloanapi.exceptions import NotFoundError, ConflictError, RuleViolation
import datetime

from src.libraryloanapi.books import service as book_service
from src.libraryloanapi.books import repository as book_repo
from src.libraryloanapi.members import repository as member_repo
from src.libraryloanapi.holds import service as hold_service


def _to_loan_output(loan_record: repo.LoanRecord):
    status = LoanStatus.ACTIVE
    if loan_record.return_date:
        status = LoanStatus.RETURNED
    elif datetime.date.today() > loan_record.due_date:
        status = LoanStatus.OVERDUE
    return LoanOutput(
        loan_id=loan_record.loan_id,
        member_id=loan_record.member_id,
        book_id=loan_record.book_id,
        copy_id=loan_record.copy_id,
        issue_date=loan_record.issue_date ,
        due_date=loan_record.due_date,
        return_date=loan_record.return_date,
        status=status
    )


def count_active_loans_by_member(member_id: int):
    loans = repo.get_loans_by_member(member_id)
    active_loans = [loan for loan in loans if loan.return_date is None]
    return len(active_loans)

def get_loans_by_member(member_id: int, skip: int, limit: int):
    loans = repo.get_loans_by_member(member_id)
    return [_to_loan_output(loan) for loan in loans[skip:skip + limit]]

def count_loans_by_member(member_id: int):
    loans = repo.get_loans_by_member(member_id)
    return len(loans)

def create_loan(loan_input: LoanInput):
    # Check if the book and member exist
    if book_repo.get_book(loan_input.book_id) is None:
        raise NotFoundError(f"Book with ID {loan_input.book_id} not found.")
    if member_repo.get_member(loan_input.member_id) is None:
        raise NotFoundError(f"Member with ID {loan_input.member_id} not found.")
    # check if member doesn't exceed the limit of 3 active loans
    if count_active_loans_by_member(loan_input.member_id) >= 3:
        raise RuleViolation(f"Member with ID {loan_input.member_id} has reached the maximum limit of active loans.")

    # check if the member has any ready holds for this book
    ready_copy_id = hold_service.get_ready_reservation(loan_input.member_id, loan_input.book_id)
    if ready_copy_id:
        copy_id = ready_copy_id
    else:
        # check if the copy is available
        available_copies = book_service.check_for_available_copies([copy.id for copy in book_repo.list_copies(loan_input.book_id)])
        if not available_copies:
            copy_id = None
            raise ConflictError(f"No available copies for book with ID {loan_input.book_id}.")
        copy_id = available_copies[0]
    
    loan_record = repo.add_loan(
        book_id=loan_input.book_id,
        copy_id=copy_id,
        member_id=loan_input.member_id,
        issue_date=datetime.date.today(),
        due_date=(datetime.date.today() + datetime.timedelta(days=14))
    )

    return _to_loan_output(loan_record)

def return_loan(loan_id: int):
    loan_record = repo.get_loan(loan_id)
    if loan_record is None:
        raise NotFoundError(f"Loan with ID {loan_id} not found.")
    if loan_record.return_date is not None:
        raise ConflictError(f"Loan with ID {loan_id} has already been returned.")
    
    updated_loan_record = repo.return_loan(loan_id, datetime.date.today())
    hold_service.promote_hold_queue(updated_loan_record.book_id, updated_loan_record.copy_id)
    return _to_loan_output(updated_loan_record)

def get_loans(skip, limit):
    loans = repo.get_loans(skip, skip + limit)
    return [_to_loan_output(loan) for loan in loans]

def get_loan(loan_id: int):
    loan_record = repo.get_loan(loan_id)
    if loan_record is None:
        raise NotFoundError(f"Loan with ID {loan_id} not found.")
    return _to_loan_output(loan_record)

def delete_loan(loan_id: int):
    loan_record = repo.get_loan(loan_id)
    if loan_record is None:
        raise NotFoundError(f"Loan with ID {loan_id} not found.")
    repo.delete_loan(loan_id)

def count_loans():
    return repo.count_loans()