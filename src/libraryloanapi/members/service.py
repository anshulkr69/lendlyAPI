from src.libraryloanapi.members import repository as repo
from src.libraryloanapi.members.schema import MemberInput, MemberOutput

from src.libraryloanapi.exceptions import ConflictError, NotFoundError
from src.libraryloanapi.loans import service as loan_service

def _to_member_output(member: repo.MemberRecord):
    books_borrowed = loan_service.count_active_loans_by_member(member.id)
    return MemberOutput(
        member_id=member.id,
        name=member.name,
        email=member.email,
        phone=member.phone,
        books_borrowed=books_borrowed
    )

def add_member(member_input: MemberInput):
    if repo.get_member_by_email(member_input.email) is not None:
        raise ConflictError(f"Member with email {member_input.email} already exists.")
    
    member = repo.add_member(
        name=member_input.name,
        email=member_input.email,
        phone=member_input.phone
    )
    return _to_member_output(member)

def get_members(skip: int, limit: int):
    members = repo.get_members(skip, skip+limit)
    return [_to_member_output(member) for member in members]

def get_member(member_id: int):
    member = repo.get_member(member_id)
    if member is None:
        raise NotFoundError(f"Member with ID {member_id} not found.")
    return _to_member_output(member)

def remove_member(member_id: int):
    member = repo.get_member(member_id)
    if member is None:
        raise NotFoundError(f"Member with ID {member_id} not found.")
    repo.remove_member(member_id)

def count_members():
    return repo.count_members()