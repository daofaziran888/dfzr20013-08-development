"""妆发接妆凭单与礼服试穿联动的专用接口。

通用资源路由继续负责列表/登记/标准动作；档位核验、签收、取件等带业务判断的
操作走本路由，并在通用动态路由之前注册，避免被 /api/{module} 抢先匹配。
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import ActionResult
from app.slot_schemas import (
    BookingPayload,
    ConfirmSlotsPayload,
    PickupPayload,
    RepairPayload,
    RescheduleStepPayload,
    SignVoucherPayload,
    StartStepPayload,
    VerifySlotsPayload,
)
from app.services import service_for
from app.services.dress_fitting import DressFittingService
from app.services.makeup import MakeupService

router = APIRouter(prefix="/api", tags=["接妆档位核验"])


def makeup_service() -> MakeupService:
    service = service_for("makeup")
    assert isinstance(service, MakeupService)
    return service


def fitting_service() -> DressFittingService:
    service = service_for("dress_fitting")
    assert isinstance(service, DressFittingService)
    return service


def unwrap(result: tuple[dict | None, str]) -> ActionResult:
    entry, message = result
    if entry is None:
        return ActionResult(ok=False, message=message)
    return ActionResult(ok=True, message=message, entry=entry)


# ---------------------------------------------------------------- 妆发接妆凭单
@router.post("/makeup/vouchers/sign", response_model=ActionResult)
def sign_voucher(payload: SignVoucherPayload) -> ActionResult:
    service = makeup_service()
    return unwrap(service.sign_voucher(payload.model_dump()))


@router.post("/makeup/vouchers/{entry_id}/verify", response_model=ActionResult)
def verify_slots(entry_id: int, payload: VerifySlotsPayload) -> ActionResult:
    service = makeup_service()
    entry, message = service.verify_slots(entry_id, payload.核验时刻)
    if entry is None:
        raise HTTPException(status_code=404, detail=message)
    return ActionResult(ok=True, message=message, entry=entry)


@router.post("/makeup/vouchers/{entry_id}/confirm-slots", response_model=ActionResult)
def confirm_slots(entry_id: int, payload: ConfirmSlotsPayload) -> ActionResult:
    service = makeup_service()
    entry, message = service.confirm_slots(entry_id, payload.核验时刻, payload.remark)
    if entry is None:
        return ActionResult(ok=False, message=message)
    return ActionResult(ok=True, message=message, entry=entry)


@router.post("/makeup/vouchers/{entry_id}/steps/start", response_model=ActionResult)
def start_step(entry_id: int, payload: StartStepPayload) -> ActionResult:
    service = makeup_service()
    return unwrap(service.start_step(entry_id, payload.步骤, payload.开工时刻))


@router.post("/makeup/vouchers/{entry_id}/steps/complete", response_model=ActionResult)
def complete_step(entry_id: int, payload: StartStepPayload) -> ActionResult:
    service = makeup_service()
    return unwrap(service.complete_step(entry_id, payload.步骤, payload.开工时刻))


@router.post("/makeup/vouchers/{entry_id}/steps/reschedule", response_model=ActionResult)
def reschedule_step(entry_id: int, payload: RescheduleStepPayload) -> ActionResult:
    service = makeup_service()
    return unwrap(
        service.reschedule_step(entry_id, payload.步骤, payload.计划开工, payload.计划完工)
    )


@router.post("/makeup/artists/bookings", response_model=ActionResult)
def add_booking(payload: BookingPayload) -> ActionResult:
    service = makeup_service()
    return unwrap(
        service.add_booking(payload.化妆师, payload.开始, payload.耗时分钟, payload.事由)
    )


# ---------------------------------------------------------------- 礼服试穿联动
@router.post("/dress_fitting/{entry_id}/repair", response_model=ActionResult)
def notify_repair(entry_id: int, payload: RepairPayload) -> ActionResult:
    service = fitting_service()
    return unwrap(service.notify_repair(entry_id, payload.返修说明, payload.可取件时刻))


@router.post("/dress_fitting/{entry_id}/pickup", response_model=ActionResult)
def confirm_pickup(entry_id: int, payload: PickupPayload) -> ActionResult:
    service = fitting_service()
    return unwrap(
        service.confirm_pickup(
            entry_id, payload.取件时刻, payload.取件人员, payload.关联接妆凭单
        )
    )
