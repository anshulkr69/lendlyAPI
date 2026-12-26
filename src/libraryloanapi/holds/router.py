from src.libraryloanapi.holds import service
from src.libraryloanapi.holds.schema import HoldInput, HoldOutput
from fastapi import APIRouter, status, Query
import math

router = APIRouter(
    prefix="/holds",
    tags=["holds"]
)

@router.post("", response_model=HoldOutput, status_code=status.HTTP_201_CREATED)
def create_hold(hold_input: HoldInput):
    return service.create_hold(hold_input)

@router.get("", status_code=status.HTTP_200_OK)
def get_holds(limit: int = Query(10, gt=0), page: int = Query(1, gt=0)):
    skip = (page - 1) * limit
    holds = service.list_holds(skip, limit)
    total = service.count_holds()
    total_pages = math.ceil(total / limit)
    return {
        "holds": holds,
        "total": total,
        "total_pages": total_pages
    }

@router.get("/{hold_id}", response_model=HoldOutput, status_code=status.HTTP_200_OK)
def get_hold(hold_id: int):
    return service.get_hold(hold_id)

@router.get("/member/{member_id}", response_model=list[HoldOutput], status_code=status.HTTP_200_OK)
def get_holds_by_member(member_id: int):
    return service.get_holds_by_member(member_id)

@router.post("/{hold_id}/cancel", response_model=HoldOutput, status_code=status.HTTP_200_OK)
def cancel_hold(hold_id: int):
    return service.cancel_hold(hold_id)