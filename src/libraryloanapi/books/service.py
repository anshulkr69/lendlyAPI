from src.libraryloanapi.books import repository as repo
from src.libraryloanapi.books.schema import BookInput, BookOutput, CopyOutput, CopyInput, CopyStatus
from src.libraryloanapi.exceptions import NotFoundError
from src.libraryloanapi.loans import repository as loan_repo
from src.libraryloanapi.holds import repository as hold_repo

def _to_book_output(book: repo.BookRecord) -> BookOutput:
    total = repo.count_copies(book.id)
    copy_ids = [copy.id for copy in repo.list_copies(book.id)]
    available = len(check_for_available_copies(copy_ids))
    return BookOutput(
        id=book.id,
        title=book.title,
        author=book.author,
        publisher=book.publisher,
        publishing_year=book.publishing_year,
        isbn=book.isbn,
        genre=book.genre,
        total_copies=total,
        available_copies=available
    )

def _to_copy_output(copy: repo.CopyRecord, status: CopyStatus):
    
    return CopyOutput(
        id=copy.id,
        book_id=copy.book_id,
        status=status
    )

def check_for_available_copies(copy_ids: list[int]):
    busy_copies = loan_repo.check_copies_availability(copy_ids)
    busy_copies = hold_repo.check_availibility_by_copy(busy_copies)
    
    return [copy_id for copy_id in copy_ids if copy_id not in busy_copies]

def add_book(book_input: BookInput) -> BookOutput:
    book = repo.add_book(
        title=book_input.title,
        author=book_input.author,
        publisher=book_input.publisher,
        publishing_year=book_input.publishing_year,
        isbn=book_input.isbn,
        genre=book_input.genre
    )
    return _to_book_output(book)


def get_book(book_id: int) -> BookOutput:
    book = repo.get_book(book_id)
    if book is None:
        raise NotFoundError(f"Book with ID {book_id} not found.")
    return _to_book_output(book)

def list_books(skip: int, limit:int) -> list[BookOutput]:
    books = repo.list_books(skip, skip+limit)
    return [_to_book_output(book) for book in books]

def count_books() -> int:
    return repo.count_books()

def add_copies(book_id: int, copy_input: CopyInput):
    if repo.get_book(book_id) is None:
        raise NotFoundError(f"Book with ID {book_id} not found.")
    copies = repo.add_copies(book_id, copy_input.count)
    return [_to_copy_output(copy, CopyStatus.AVAILABLE) for copy in copies]

def list_copies_by_book(book_id: int, available_only: bool | None = None):
    if repo.get_book(book_id) is None:
        raise NotFoundError(f"Book with ID {book_id} not found.")
    copies = repo.list_copies(book_id)
    available_copy_ids = check_for_available_copies([copy.id for copy in copies])
    if available_only:
        copies = [copy for copy in copies if copy.id in available_copy_ids]
    return [_to_copy_output(copy, CopyStatus.AVAILABLE if copy.id in available_copy_ids else CopyStatus.LOANED) for copy in copies]

def remove_copy(copy_id: int):
    if repo.get_copy(copy_id) is None:
        raise NotFoundError(f"Copy with ID {copy_id} not found.")
    repo.remove_copy(copy_id)
    return True
