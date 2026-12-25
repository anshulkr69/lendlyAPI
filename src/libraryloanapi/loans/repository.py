from dataclasses import dataclass
import datetime

@dataclass
class LoanRecord:
    loan_id: int
    book_id: int
    copy_id: int
    member_id:int
    issue_date: datetime.date
    due_date: datetime.date
    return_date: datetime.date | None

next_loan_id = 1
_loan_db: dict[int, LoanRecord] = {}

def add_loan(book_id, copy_id, member_id, issue_date, due_date, return_date=None):
    global next_loan_id

    loan = LoanRecord(
        loan_id=next_loan_id,
        book_id=book_id,
        copy_id=copy_id,
        member_id=member_id,
        issue_date=issue_date,
        due_date=due_date,
        return_date=return_date
    )

    _loan_db[next_loan_id] = loan
    next_loan_id += 1
    return loan

def get_loans(start, end):
    return list(_loan_db.values())[start:end]

def get_loan(loan_id):
    return _loan_db.get(loan_id)

def get_loans_by_member(member_id):
    return [loan for loan in _loan_db.values() if loan.member_id == member_id]

def return_loan(loan_id, return_date):
    loan = _loan_db.get(loan_id)
    loan.return_date = return_date
    return loan

def get_loans_by_copy(copy_id):
    return [loan for loan in _loan_db.values() if loan.copy_id == copy_id]

def delete_loan(loan_id):
    del _loan_db[loan_id]

def check_copies_availability(copy_ids: list[int]):
    busy_copies = []
    for loan in _loan_db.values():
        if loan.copy_id in copy_ids and loan.return_date is None:
            busy_copies.append(loan.copy_id)
    return [copy_id for copy_id in copy_ids if copy_id not in busy_copies]

def count_loans():
    return len(_loan_db)

def reset():
    global next_loan_id
    next_loan_id = 1
    _loan_db.clear()