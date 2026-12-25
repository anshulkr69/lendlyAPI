from fastapi import APIRouter,status, Query

from src.libraryloanapi.loans import service
from src.libraryloanapi.loans.schema import LoanInput, LoanOutput

router = APIRouter(
    prefix="/loans",
    tags=["loans"]
)

@router.post('', response_model=LoanOutput, status_code = status.HTTP_201_CREATED)
def create_loan(loan_input: LoanInput):
    return service.create_loan(loan_input)

@router.get('', status_code=status.HTTP_200_OK)
def get_loans(limit: int = Query(10, ge=1, le=100), page:int = Query(1, ge=1), member_id: int = Query(None, gt=0)):
    if member_id is not None:
        loans = service.get_loans_by_member(member_id, (page - 1) * limit, limit)
        total = service.count_loans_by_member(member_id)
        total_pages = (total + limit - 1) // limit if total > 0 else 1
    else:
        loans = service.get_loans((page - 1) * limit, limit)
        total = service.count_loans()
        total_pages = (total + limit - 1) // limit if total > 0 else 1
    return {
        "loans": loans,
        "total": total,
        "total_pages": total_pages
    }

@router.get('/{loan_id}', response_model=LoanOutput, status_code=status.HTTP_200_OK)
def get_loan(loan_id: int):
    return service.get_loan(loan_id)

@router.post('/{loan_id}/return', response_model=LoanOutput, status_code=status.HTTP_200_OK)
def return_loan(loan_id: int):
    return service.return_loan(loan_id)

@router.delete('/{loan_id}', status_code=status.HTTP_204_NO_CONTENT)
def delete_loan(loan_id: int):
    service.delete_loan(loan_id)