from fastapi import APIRouter

from classqueue.api.v1.auth import router as auth_router
from classqueue.api.v1.bookings import router as bookings_router
from classqueue.api.v1.trainings import router as trainings_router
from classqueue.api.v1.users import router as users_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(trainings_router)
router.include_router(bookings_router)
