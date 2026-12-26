'''IMPORTANT NOTE: This file bends our consistency by allowing the router call a service function
 of hold module to prevent circular import between hold and book service modules.'''

from fastapi import status, APIRouter, Query
import math

from src.libraryloanapi.books.schema import BookInput, BookOutput, CopyInput, CopyOutput
from src.libraryloanapi.books import service
from src.libraryloanapi.holds import service as hold_service

router = APIRouter(prefix="/books", tags=["Books"])

@router.post("", response_model=BookOutput, status_code=status.HTTP_201_CREATED)
def add_book(book: BookInput):
    return service.add_book(book)

@router.get("", status_code=status.HTTP_200_OK)
def get_books(limit: int = Query(10, ge=1, le=100), page:int = Query(1, ge=1)):
    skip = (page - 1) * limit
    total = service.count_books()
    total_pages = math.ceil(total / limit) if total > 0 else 1
    return {
        "books": service.list_books(skip, limit),
        "total": total,
        "total_pages": total_pages
    }

@router.get("/{book_id}", response_model=BookOutput, status_code=status.HTTP_200_OK)
def get_book(book_id: int):
    return service.get_book(book_id)

@router.post("/{book_id}/copies", response_model=list[CopyOutput], status_code=status.HTTP_201_CREATED)
def create_copies(book_id: int, copy_input: CopyInput):
    copies = service.add_copies(book_id, copy_input)
    for copy in copies:
        # Check if there are any queued holds for this book
        hold_service.promote_hold_queue(book_id, copy.id)
    return copies

@router.get("/{book_id}/copies", response_model=list[CopyOutput], status_code=status.HTTP_200_OK)
def get_copies(book_id: int, available_only: bool = False):
    return service.list_copies_by_book(book_id, available_only=available_only)

@router.delete("/copies/{copy_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_copy(copy_id: int):
    service.remove_copy(copy_id)