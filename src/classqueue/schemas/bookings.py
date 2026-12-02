from uuid import UUID

from pydantic import BaseModel, ConfigDict

from classqueue.domain.booking import BookingStatus


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: UUID
    training_session_id: UUID
    status: BookingStatus
