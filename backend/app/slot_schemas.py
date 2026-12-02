"""妆发接妆凭单、礼服试穿联动接口的请求契约。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class StepInput(BaseModel):
    步骤: str
    耗时分钟: int = Field(gt=0)
    需要礼服: bool = False
    独立完成: bool = True
    化妆师: str | None = None
    计划开工: str | None = None


class SignVoucherPayload(BaseModel):
    化妆师: str
    礼服试穿编号: int
    发型设计: str = ""
    登记编号: str | None = None
    化妆师到店: str = "09:00"
    试妆日期: str = ""
    当天时间: str = ""
    步骤: list[StepInput] = Field(default_factory=list)
    备注说明: str = ""


class VerifySlotsPayload(BaseModel):
    核验时刻: str | None = None


class ConfirmSlotsPayload(BaseModel):
    核验时刻: str | None = None
    remark: str | None = None


class StartStepPayload(BaseModel):
    步骤: str
    开工时刻: str | None = None


class RescheduleStepPayload(BaseModel):
    步骤: str
    计划开工: str
    计划完工: str | None = None


class BookingPayload(BaseModel):
    化妆师: str
    开始: str
    耗时分钟: int = Field(gt=0, default=60)
    事由: str = "外部预约"


class RepairPayload(BaseModel):
    返修说明: str = ""
    可取件时刻: str | None = None


class PickupPayload(BaseModel):
    取件时刻: str
    取件人员: str = ""
    关联接妆凭单: int | None = None


class GenericActionPayload(BaseModel):
    action: str
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None
