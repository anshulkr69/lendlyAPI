from pydantic import BaseModel, Field, EmailStr
from typing import Optional

class MemberInput(BaseModel):
    name: str = Field(min_length=2, max_length=100, description="Name of the member")
    email: EmailStr = Field(description="Email address of the member")
    phone: Optional[str] = Field(None, max_length=15, description="Phone number of the member without country code")

class MemberOutput(BaseModel):
    member_id: int = Field(description="Unique identifier for the member")
    name: str = Field(description="Name of the member")
    email: EmailStr = Field(description="Email address of the member")
    phone: Optional[str] = Field(None, description="Phone number of the member without country code")
    books_borrowed: int = Field(description="Number of books currently borrowed by the member")

# class MemberUpdate(BaseModel):
#     name: Optional[str] = Field(None, max_length=100, description="Updated name of the member")
#     email: Optional[EmailStr] = Field(None, description="Updated email address of the member")
#     phone: Optional[str] = Field(None, max_length=10, description="Updated phone number of the member without country code")