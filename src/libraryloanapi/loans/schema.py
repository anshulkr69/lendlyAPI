from pydantic import BaseModel, Field
import datetime
from enum import StrEnum

class LoanStatus(StrEnum):
    ACTIVE = "active"
    RETURNED = "returned"
    OVERDUE = "overdue"

class LoanInput(BaseModel):
    member_id: int = Field(gt=0, description="Unique identifier for the user")
    book_id: int = Field(gt=0, description="Unique identifier for the copy")
    

class LoanOutput(BaseModel):
    loan_id: int = Field(description="Unique identifier for the loan")
    member_id: int = Field(description="Unique identifier for the user")
    book_id: int = Field(description="Unique identifier for the book")
    copy_id: int = Field(description="Unique identifier for the copy")
    issue_date: datetime.date = Field(description="Date when the loan was issued")
    due_date: datetime.date = Field(description="Due date for returning the loaned copy")
    return_date: datetime.date | None = Field(default=None, description="Date when the loaned copy was returned (if applicable)")
    status: LoanStatus = Field(description="Status of the loan (active, returned, overdue)")
