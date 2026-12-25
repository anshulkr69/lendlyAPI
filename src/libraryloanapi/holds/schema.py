from pydantic import BaseModel, Field
from typing import Optional
from enum import StrEnum
import datetime

class HoldStatus(StrEnum):
    QUEUED = "queued"
    READY = "ready"
    FULFILLED = "fulfilled"
    CANCELED = "canceled"
    EXPIRED = "expired"

class HoldInput(BaseModel):
    member_id: int = Field(gt=0, description="Unique identifier for the user")
    book_id: int = Field(gt=0, description="Unique identifier for the book")

class HoldOutput(BaseModel):
    hold_id: int = Field(description="Unique identifier for the hold")
    member_id: int = Field(description="Unique identifier for the user")
    book_id: int = Field(description="Unique identifier for the book")
    copy_id: Optional[int] = Field(description="Unique identifier for the copy of the book, if assigned")
    queue_position: Optional[int] = Field(description="Position of the hold in the queue")
    placed_at: datetime.datetime = Field(description="Time when the hold was placed")
    status: HoldStatus = Field(description="Status of the hold (queued, fulfilled, canceled)")
    ready_at: Optional[datetime.datetime] = Field(description="Time when the hold is ready")
    expires_at: Optional[datetime.datetime] = Field(description="Time when the hold expires, if applicable")