import pytest

from classqueue.domain.booking import BookingStatus, initial_booking_status


@pytest.mark.parametrize(
    ("capacity", "confirmed_count", "expected"),
    [
        pytest.param(10, 0, BookingStatus.CONFIRMED, id="empty-session"),
        pytest.param(10, 9, BookingStatus.CONFIRMED, id="last-place"),
        pytest.param(10, 10, BookingStatus.WAITLISTED, id="full-session"),
    ],
)
def test_initial_booking_status(
    capacity: int,
    confirmed_count: int,
    expected: BookingStatus,
) -> None:
    result = initial_booking_status(
        capacity=capacity,
        confirmed_count=confirmed_count,
    )

    assert result == expected
