from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .exceptions import ConflictError, NotFoundError, RuleViolation

app = FastAPI(title="Library Loan API")

@app.exception_handler(NotFoundError)
async def not_found_handler(request: Request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})

@app.exception_handler(ConflictError)
async def conflict_handler(request: Request, exc: ConflictError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})   

@app.exception_handler(RuleViolation)
async def rule_violation_handler(request: Request, exc: RuleViolation):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


from src.libraryloanapi.books.router import router as books_router
app.include_router(books_router, prefix="/api/v1")

from src.libraryloanapi.members.router import router as members_router
app.include_router(members_router, prefix="/api/v1")

from src.libraryloanapi.loans.router import router as loans_router
app.include_router(loans_router, prefix="/api/v1")

from src.libraryloanapi.holds.router import router as holds_router
app.include_router(holds_router, prefix="/api/v1")