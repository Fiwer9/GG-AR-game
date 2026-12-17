"""Административное API (/api/v1/admin/*), доступно только role=admin (ТЗ v4, п. 4.19)."""
from fastapi import APIRouter

from app.api.v1.endpoints.admin import attendance, catalog, game, org, reports, system, users, wheel

router = APIRouter(prefix="/admin")
for _module in (users, org, game, catalog, attendance, reports, wheel, system):
    router.include_router(_module.router)
