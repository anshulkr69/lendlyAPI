from src.libraryloanapi.members.schema import MemberInput, MemberOutput
from src.libraryloanapi.members import service

from fastapi import APIRouter, Query, status

router = APIRouter(prefix="/members", tags=['Members'])

@router.post("", response_model=MemberOutput, status_code=status.HTTP_201_CREATED)
def add_member(member_input: MemberInput):
    return service.add_member(member_input)

@router.get("", status_code=status.HTTP_200_OK)
def get_members(limit: int = Query(10, ge=1, le=100), page: int = Query(1, ge=1)):
    skip = (page - 1) * limit
    total = service.count_members()
    total_pages = (total + limit - 1) // limit if total > 0 else 1
    return {
        "members": service.get_members(skip, limit),
        "total": total,
        "total_pages": total_pages
    }

@router.get("/{member_id}", response_model=MemberOutput, status_code=status.HTTP_200_OK)
def get_member(member_id: int):
    return service.get_member(member_id)

@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(member_id: int):
    service.remove_member(member_id)