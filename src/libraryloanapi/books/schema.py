from pydantic import BaseModel, Field, field_validator, model_validator
from enum import StrEnum
from typing import Optional, List
    
class CopyStatus(StrEnum):
    AVAILABLE = "available"
    BORROWED = "borrowed"

class BookInput(BaseModel):
    title: str = Field(min_length=1, max_length=100, description="Title or Name of the book")
    author: str = Field(min_length=1, max_length=100, description="Author of the book")
    publisher: str = Field(min_length=1, max_length=100, description="Publisher of the book")
    publishing_year: int = Field(gt=1400, lt=2027, description="Publishing year of the book")
    isbn: Optional[str] = Field(None, min_length=10, max_length=13, description="ISBN of the book")
    genre: Optional[List[str]] = Field(None, description="Genre(s) of the book")

    @field_validator("title", "author", "publisher", mode="before")
    @classmethod
    def validate_fields(cls, v):
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("title", "author", "publisher", mode="before")
    @classmethod
    def validate_fields_after(cls, v):
        if isinstance(v, str) and not v:
            raise ValueError("Field cannot be empty")
        return v


class BookOutput(BaseModel):
    id: int = Field(description="Unique identifier for the book")
    title: str = Field(description="Title or Name of the book")
    author: str = Field(description="Author of the book")
    publisher: str = Field(description="Publisher of the book")
    publishing_year: int = Field(description="Publishing year of the book")
    isbn: Optional[str] = Field(None, description="ISBN of the book")
    genre: Optional[List[str]] = Field(None, description="Genre(s) of the book")
    total_copies: int = Field(description="Total number of copies of the book")
    available_copies: int = Field(description="Number of available copies of the book")

    @model_validator(mode="after")
    def validate_copies(self):
        if self.available_copies > self.total_copies:
            raise ValueError("Available copies cannot exceed total copies")
        return self

class BookUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=100, description="Title or Name of the book")
    author: Optional[str] = Field(None, max_length=100, description="Author of the book")
    publisher: Optional[str] = Field(None, max_length=100, description="Publisher of the book")
    publishing_year: Optional[int] = Field(None, gt=1400, lt=2027, description="Publishing year of the book")
    isbn: Optional[str] = Field(None, min_length=10, max_length=13, description="ISBN of the book")
    genre: Optional[List[str]] = Field(None, description="Genre(s) of the book")
    total_copies: Optional[int] = Field(None, ge=0, description="Total number of copies of the book")
    available_copies: Optional[int] = Field(None, ge=0, description="Number of available copies of the book")

    @model_validator(mode="after")
    def validate_copies(self):
        if self is None:
            raise ValueError("Provide some payload to update the book")
        if self.total_copies is not None and self.available_copies is not None:
            if self.available_copies > self.total_copies:
                raise ValueError("Available copies cannot exceed total copies")
        return self

class CopyInput(BaseModel):
    # book_id: int = Field(gt=0, description="Unique identifier for the book")
    count: int = Field(gt=0, description="Number of copies to add")

class CopyOutput(BaseModel):
    id: int = Field(description="Unique identifier for the copy")
    book_id: int = Field(description="Unique identifier for the book")
    status: CopyStatus = Field(description="Status of the copy (available, borrowed)")

class CopyUpdate(BaseModel):
    status: Optional[CopyStatus] = Field(None, description="Status of the copy (available, borrowed)")