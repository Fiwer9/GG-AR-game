from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin, calendar, dynamic, profile,
    auth,
    fortune_wheel,
    game,
    manager,
    office_visits,
    shop,
    users,
    wallet,
)
from app.api.v1.endpoints.attendance.router import router as attendance_router

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(wallet.router)
api_router.include_router(office_visits.router)
api_router.include_router(game.router)
api_router.include_router(shop.router)
api_router.include_router(fortune_wheel.router)
api_router.include_router(manager.router)
api_router.include_router(admin.router)
api_router.include_router(attendance_router)


api_router.include_router(dynamic.router)
api_router.include_router(profile.router)
api_router.include_router(calendar.router)

from app.api.v1.endpoints import personal

api_router.include_router(personal.router)

from app.api.v1.endpoints import merch

api_router.include_router(merch.router)

from app.api.v1.endpoints import inventory_admin, metrics

api_router.include_router(inventory_admin.router)
api_router.include_router(metrics.router)

from app.api.v1.endpoints import ranking

api_router.include_router(ranking.router)
