from dataclasses import dataclass

@dataclass
class BookRecord:
    id: int
    title: str
    author: str
    publisher: str
    publishing_year: int
    isbn: str | None = None
    genre: list[str] | None = None

@dataclass
class CopyRecord:
    id: int
    book_id: int

next_book_id = 1
next_copy_id = 1
_book_db: dict[int, BookRecord] = {}
_copy_db: dict[int, CopyRecord] = {}

def add_book(title, author, publisher, publishing_year, isbn, genre):
    global next_book_id
    book = BookRecord(
        id=next_book_id,
        title=title,
        author=author,
        publisher=publisher,
        publishing_year=publishing_year,
        isbn=isbn,
        genre=genre
    )
    # Add the book to the database
    _book_db[next_book_id] = book
    next_book_id += 1
    return book

def get_book(book_id):
    return _book_db.get(book_id)

def list_books(start, end):
    return list(_book_db.values())[start:end]

def add_copies(book_id, count):
    global next_copy_id
    for i in range(count):
        copy = CopyRecord(
            id=next_copy_id,
            book_id=book_id
        )
        # Add the copy to the database
        _copy_db[next_copy_id] = copy
        next_copy_id += 1
    return list(_copy_db.values())[-count:]

def get_copy(copy_id):
    return _copy_db.get(copy_id)

def list_copies(book_id: int | None = None):
    if book_id:
        return [copy for copy in _copy_db.values() if copy.book_id == book_id]
    return list(_copy_db.values())

def remove_copy(copy_id):
    del _copy_db[copy_id]

def count_copies(book_id):
    return len([copy for copy in _copy_db.values() if copy.book_id == book_id])

def reset():
    global next_book_id, next_copy_id
    next_book_id = 1
    next_copy_id = 1
    _book_db.clear()
    _copy_db.clear()

def count_books():
    return len(_book_db)

