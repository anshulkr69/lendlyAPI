from dataclasses import dataclass

@dataclass
class MemberRecord:
    id: int
    name: str
    email: str
    phone: str | None = None

next_member_id = 1
_member_db: dict[int, MemberRecord] = {}

def add_member(name, email, phone=None):
    global next_member_id
    member = MemberRecord(
        id=next_member_id,
        name=name,
        email=email,
        phone=phone
    )
    # Add the member to the database
    _member_db[next_member_id] = member
    next_member_id += 1
    return member

def get_members(start, end):
    return list(_member_db.values())[start:end]

def get_member(member_id: int):
    return _member_db.get(member_id)

def remove_member(member_id: int):
    del _member_db[member_id]

def get_member_by_email(email: str):
    for member in _member_db.values():
        if member.email == email:
            return member
    return None

def count_members():
    return len(_member_db)

def reset():
    global next_member_id
    next_member_id = 1
    _member_db.clear()