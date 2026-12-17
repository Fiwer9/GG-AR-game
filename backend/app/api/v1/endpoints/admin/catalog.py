from fastapi import APIRouter, status

from app.core.dependencies import AdminUser, DbSession
from app.schemas.admin import MilestoneCreate, MilestoneUpdate, ShopItemCreate, ShopItemUpdate
from app.services.admin import catalog_service as svc

router = APIRouter(tags=["Admin: shop & milestones"])


@router.get("/shop-items")
def list_items(admin: AdminUser, db: DbSession, category: str | None = None, is_active: bool | None = None) -> list[dict]:
    return svc.list_items(db, category, is_active)


@router.post("/shop-items", status_code=status.HTTP_201_CREATED)
def create_item(data: ShopItemCreate, admin: AdminUser, db: DbSession) -> dict:
    return svc.item_view(db, svc.create_item(db, admin, data.model_dump()))


@router.patch("/shop-items/{item_id}")
def update_item(item_id: int, data: ShopItemUpdate, admin: AdminUser, db: DbSession) -> dict:
    return svc.item_view(db, svc.update_item(db, admin, item_id, data.model_dump(exclude_unset=True)))


@router.delete("/shop-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, admin: AdminUser, db: DbSession) -> None:
    svc.delete_item(db, admin, item_id)


@router.get("/milestones")
def list_milestones(admin: AdminUser, db: DbSession) -> list[dict]:
    return svc.list_milestones(db)


@router.post("/milestones", status_code=status.HTTP_201_CREATED)
def create_milestone(data: MilestoneCreate, admin: AdminUser, db: DbSession) -> dict:
    return svc.milestone_view(db, svc.create_milestone(db, admin, data.model_dump()))


@router.patch("/milestones/{mid}")
def update_milestone(mid: int, data: MilestoneUpdate, admin: AdminUser, db: DbSession) -> dict:
    return svc.milestone_view(db, svc.update_milestone(db, admin, mid, data.model_dump(exclude_unset=True)))


@router.delete("/milestones/{mid}", status_code=status.HTTP_204_NO_CONTENT)
def delete_milestone(mid: int, admin: AdminUser, db: DbSession) -> None:
    svc.delete_milestone(db, admin, mid)
