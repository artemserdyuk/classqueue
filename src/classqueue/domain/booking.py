from enum import StrEnum


class BookingStatus(StrEnum):
    CONFIRMED = "confirmed"
    WAITLISTED = "waitlisted"
    CANCELLED = "cancelled"


def initial_booking_status(
    *,
    capacity: int,
    confirmed_count: int,
) -> BookingStatus:
    """Choose the status of a new booking using the current occupancy."""
    if confirmed_count < capacity:
        return BookingStatus.CONFIRMED

    return BookingStatus.WAITLISTED
