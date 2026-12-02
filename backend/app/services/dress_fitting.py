"""礼服试穿领域服务。

在通用试穿记录之外，承接与妆发接妆凭单联动的衣件放行：

- 裁缝返修通知推后实际可到位时间，并写明返修后可取件时刻；
- 取件确认关联接妆凭单，工作人员按实际兑现时间放行礼服、安排晚到交接；
- 取件确认后，关联凭单上「需穿礼服」的步骤才具备开工条件。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.services.clock import format_clock, parse_clock
from app.store import store


class DressFittingService(BaseModuleService):
    MODULE = "dress_fitting"
    ENTITY = "试穿记录"
    OPERATION_TERM = "确认试穿"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "礼服款式", "尺码修改", "试穿日期", "取件时间", "返修状态", "返修可取件",
        "取件确认时刻", "关联接妆凭单", "登记编号", "负责人", "生效版本", "备注说明",
    ]
    REQUIRED_FIELDS = ["礼服款式", "尺码修改", "试穿日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认试穿": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def notify_repair(
        self,
        entry_id: int,
        note: str = "",
        ready_at: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """裁缝返修通知：礼服 9 点不能到位，登记返修说明与实际可取件时刻。"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            entry["返修状态"] = "返修中"
            entry["返修说明"] = note.strip() or "礼服需返修，原定取件时间顺延"
            entry["取件确认时刻"] = None
            if ready_at is not None:
                moment = parse_clock(ready_at)
                if moment is None:
                    return None, "返修后可取件时刻格式无法识别，应形如 10:30"
                entry["返修可取件"] = format_clock(moment)
            entry.setdefault("返修记录", []).append({
                "返修说明": entry["返修说明"],
                "返修可取件": entry.get("返修可取件"),
            })
            affected = self._linked_vouchers(entry)
            return entry, (
                f"返修已登记，礼服可取件不早于 {entry.get('返修可取件', '待通知')}；"
                f"关联接妆凭单 {', '.join(str(v['id']) for v in affected) or '无'} 的礼服步骤暂停排期"
            )

    def confirm_pickup(
        self,
        entry_id: int,
        pickup_at: str,
        pickup_person: str = "",
        voucher_id: int | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """取件确认：工作人员凭接妆凭单按实际兑现时间放行礼服。"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            moment = parse_clock(pickup_at)
            if moment is None:
                return None, "取件时刻格式无法识别，应形如 10:30"
            ready = parse_clock(entry.get("返修可取件"))
            if entry.get("返修状态") == "返修中" and ready is not None and moment < ready:
                return None, (
                    f"礼服仍在返修，最早 {entry['返修可取件']} 可取件，"
                    "不能提前放行"
                )
            target_voucher = voucher_id
            linked = entry.setdefault("关联接妆凭单", [])
            if target_voucher is not None and target_voucher not in linked:
                linked.append(target_voucher)
            entry["取件确认时刻"] = format_clock(moment)
            entry["取件人员"] = pickup_person.strip()
            entry["取件凭单"] = target_voucher
            entry["返修状态"] = "已取件"
            if entry["status"] in ("草稿", "待确认"):
                entry["status"] = "已确认"
                entry["pending"] = False

            released: list[str] = []
            for voucher in self._linked_vouchers(entry):
                for step in voucher.get("接妆步骤", []):
                    if step.get("需要礼服") and step["状态"] == "未开始":
                        step.setdefault("换档记录", []).append({
                            "取件确认": format_clock(moment),
                            "说明": "礼服已放行，可凭此单续办后半程",
                        })
                        released.append(step["步骤"])
            message = f"礼服已于 {format_clock(moment)} 放行"
            if released:
                message += f"，凭单上礼服步骤（{'、'.join(released)}）可继续办理"
            return entry, message

    def _linked_vouchers(self, entry: dict[str, Any]) -> list[dict[str, Any]]:
        ids = entry.get("关联接妆凭单", []) or []
        return [
            row for row in store.rows("makeup")
            if row.get("id") in ids and "接妆步骤" in row
        ]
