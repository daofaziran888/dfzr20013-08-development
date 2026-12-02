"""妆发造型领域服务。

除通用登记/动作骨架外，这里承载「妆发接妆凭单」的当天到位档位核验：

- 凭单关联礼服试穿单（衣件）与当班化妆师，签收时冻结原步骤、耗时和化妆师；
- 档位规则用实际可到位时间（化妆师到店、礼服取件确认）核对每个步骤的开工条件；
- 同一化妆师重叠时段不得同时承担两个必须由本人完成的步骤，外部预约计入占用；
- 换档只允许改仍未开始的步骤，已签收/已开始的原始内容保留。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.services.base import BaseModuleService
from app.services.clock import format_clock, overlaps, parse_clock
from app.store import store

STEP_STATUSES = ["未开始", "进行中", "已完成"]
VOUCHER_STATUSES = ["已签收", "已核验", "执行中", "已完成", "已撤回"]


class MakeupService(BaseModuleService):
    MODULE = "makeup"
    ENTITY = "妆发接妆凭单"
    OPERATION_TERM = "确认造型"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "化妆师", "发型设计", "试妆日期", "当天时间", "礼服试穿编号", "化妆师到店",
        "核验时刻", "档位状态", "登记编号", "负责人", "生效版本", "备注说明",
    ]
    REQUIRED_FIELDS = ["化妆师", "发型设计", "试妆日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认造型": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    # ------------------------------------------------------------------ 签收
    def sign_voucher(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        """化妆师签收接妆凭单：关联礼服衣件，冻结步骤、耗时与本人承担关系。"""
        with store.edit(self.MODULE):
            fitting = store.find("dress_fitting", int(values["礼服试穿编号"]))
            if fitting is None:
                return None, f"礼服试穿单 {values['礼服试穿编号']} 不存在，无法关联衣件"
            artist = str(values["化妆师"]).strip()
            arrival = parse_clock(values.get("化妆师到店"))
            if arrival is None:
                return None, "化妆师到店时间格式无法识别，应形如 09:00"

            steps: list[dict[str, Any]] = []
            for index, raw in enumerate(values.get("步骤") or [], start=1):
                name = str(raw.get("步骤") or "").strip()
                if not name:
                    return None, f"第 {index} 个步骤缺少名称"
                duration = int(raw.get("耗时分钟") or 0)
                if duration <= 0:
                    return None, f"步骤「{name}」耗时必须为正整数分钟"
                needs_dress = bool(raw.get("需要礼服", False))
                independent = bool(raw.get("独立完成", True))
                step_artist = str(raw.get("化妆师") or artist).strip() or artist
                steps.append({
                    "步骤": name,
                    "耗时分钟": duration,
                    "需要礼服": needs_dress,
                    "独立完成": independent,
                    # 必须由本人完成：不可独立完成的协作步骤仍以记录的化妆师为承担人
                    "化妆师": step_artist,
                    "本人完成": not independent,
                    "计划开工": None,
                    "计划完工": None,
                    "状态": "未开始",
                    "实际开工": None,
                    "实际完工": None,
                    "签收快照": {
                        "步骤": name,
                        "耗时分钟": duration,
                        "需要礼服": needs_dress,
                        "独立完成": independent,
                        "化妆师": step_artist,
                    },
                    "换档记录": [],
                })

            rows = store.rows(self.MODULE)
            entry: dict[str, Any] = {
                "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
                "status": "待确认",
                "pending": True,
                "abnormal": False,
                "化妆师": artist,
                "发型设计": str(values.get("发型设计") or ""),
                "试妆日期": str(values.get("试妆日期") or fitting.get("试穿日期") or ""),
                "当天时间": str(values.get("当天时间") or ""),
                "礼服试穿编号": fitting["id"],
                "礼服款式": fitting.get("礼服款式", ""),
                "化妆师到店": format_clock(arrival),
                "核验时刻": None,
                "档位状态": "已签收",
                "登记编号": str(values.get("登记编号") or self._next_code(rows)),
                "负责人": artist,
                "生效版本": "v1",
                "备注说明": str(values.get("备注说明") or ""),
                "接妆步骤": steps,
                "外部预约": [],
                "核验结论": None,
            }
            rows.append(entry)
            # 双向关联：试穿单记录凭单，方便试穿人员按单放行礼服、安排晚到交接
            fitting.setdefault("关联接妆凭单", [])
            if entry["id"] not in fitting["关联接妆凭单"]:
                fitting["关联接妆凭单"].append(entry["id"])
            return entry, "接妆凭单已签收，原始步骤、耗时和化妆师已冻结"

    # ------------------------------------------------------------------ 核验
    def verify_slots(
        self, entry_id: int, verify_at: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        """按实际可到位时间核验各步骤开工条件与化妆师占用上限（不落库）。"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            if "接妆步骤" not in entry:
                return None, "该记录不是接妆凭单，暂无步骤可核验"
            report = self._build_report(entry, verify_at)
            return {"entry": entry, "report": report}, "档位核验完成"

    def confirm_slots(
        self, entry_id: int, verify_at: str | None = None, remark: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        """确认可到位档位：把可兑现的开工/完工时刻写回未开始步骤，礼服步骤等取件。"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            if "接妆步骤" not in entry:
                return None, "该记录不是接妆凭单，无法确认档位"
            report = self._build_report(entry, verify_at)
            for item in report["步骤"]:
                step = self._find_step(entry, item["步骤"])
                if step is None or step["状态"] != "未开始":
                    continue
                if item["可兑现"]:
                    step["计划开工"] = format_clock(item["计划开工"])
                    step["计划完工"] = format_clock(item["计划完工"])
                elif step["计划开工"] is None:
                    # 受礼服/占用限制暂不能排的步骤保持空档位，等取件确认后续办
                    step["计划开工"] = None
                    step["计划完工"] = None
            entry["核验时刻"] = report["核验时刻"]
            entry["核验结论"] = {
                "可到位步骤": report["可到位步骤"],
                "礼服受限步骤": report["礼服受限步骤"],
                "占用受限步骤": [item["步骤"] for item in report["步骤"] if item["占用冲突"]],
                "化妆师占用区间": report["化妆师占用区间"],
                "建议取件不早于": report["建议取件不早于"],
                "备注": remark or "",
            }
            entry["档位状态"] = "已核验"
            if entry["status"] in ("草稿", "待确认"):
                entry["status"] = "已确认"
                entry["pending"] = False
            return {"entry": entry, "report": report}, "可到位档位已确认并写回凭单"

    # ------------------------------------------------------------------ 执行/换档
    def start_step(
        self, entry_id: int, step_name: str, at: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            step = self._find_step(entry, step_name)
            if step is None:
                return None, f"步骤「{step_name}」不在原签收清单内"
            if step["状态"] != "未开始":
                return None, f"步骤「{step_name}」已{step['状态']}，不能重复开工"
            moment = parse_clock(at) if at else parse_clock(entry.get("核验时刻"))
            if moment is None:
                return None, "缺少开工时刻，请先确认档位或显式传入开工时刻"
            conflict = self._artist_conflict(entry, step, moment, moment + step["耗时分钟"])
            if conflict:
                return None, f"化妆师 {step['化妆师']} 在 {format_clock(moment)} 已有「{conflict}」，重叠时段不能再接本人工作"
            if step["需要礼服"] and not self._dress_ready(entry, moment):
                return None, f"步骤「{step_name}」需穿礼服完成，礼服取件尚未确认，不能早于取件开工"
            step["状态"] = "进行中"
            step["实际开工"] = format_clock(moment)
            if step["计划开工"] is None:
                step["计划开工"] = format_clock(moment)
                step["计划完工"] = format_clock(moment + step["耗时分钟"])
            entry["档位状态"] = "执行中"
            entry["status"] = "已确认"
            entry["pending"] = False
            return entry, f"步骤「{step_name}」已开工"

    def complete_step(
        self, entry_id: int, step_name: str, at: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            step = self._find_step(entry, step_name)
            if step is None:
                return None, f"步骤「{step_name}」不在原签收清单内"
            if step["状态"] != "进行中":
                return None, f"步骤「{step_name}」尚未开工，无法完工"
            started = parse_clock(step["实际开工"])
            moment = parse_clock(at) if at else (
                started + step["耗时分钟"] if started is not None else None
            )
            if moment is None:
                return None, "缺少完工时刻"
            step["状态"] = "已完成"
            step["实际完工"] = format_clock(moment)
            if all(item["状态"] == "已完成" for item in entry["接妆步骤"]):
                entry["档位状态"] = "已完成"
            return entry, f"步骤「{step_name}」已完工"

    def reschedule_step(
        self,
        entry_id: int,
        step_name: str,
        planned_start: str,
        planned_end: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """换档：只允许调整仍未开始的步骤；签收的原始步骤、耗时、化妆师保留。"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            step = self._find_step(entry, step_name)
            if step is None:
                return None, f"步骤「{step_name}」不在原签收清单内"
            if step["状态"] != "未开始":
                return None, f"步骤「{step_name}」已{step['状态']}，换档只能更改仍未开始的步骤"
            start = parse_clock(planned_start)
            if start is None:
                return None, "计划开工时间格式无法识别，应形如 10:30"
            end = parse_clock(planned_end) if planned_end else start + step["耗时分钟"]
            if end <= start:
                return None, "计划完工必须晚于计划开工"
            if step["需要礼服"] and not self._dress_ready(entry, start):
                return None, "需穿礼服的步骤不能早于取件确认，待取件后再换档"
            conflict = self._artist_conflict(entry, step, start, end)
            if conflict:
                return None, (
                    f"化妆师 {step['化妆师']} {conflict['开始']}-{conflict['结束']} "
                    f"已承担「{conflict['事由']}」，重叠时段换档失败"
                )
            step["换档记录"].append({
                "原计划开工": step["计划开工"],
                "原计划完工": step["计划完工"],
                "改后开工": format_clock(start),
                "改后完工": format_clock(end),
            })
            step["计划开工"] = format_clock(start)
            step["计划完工"] = format_clock(end)
            return entry, f"步骤「{step_name}」已换档，原始签收内容保留"

    def add_booking(
        self, artist: str, start_text: str, duration: int, reason: str
    ) -> tuple[dict[str, Any] | None, str]:
        """登记化妆师当班的外部预约（如另一位 9:30 预约），计入本人占用上限。"""
        start = parse_clock(start_text)
        if start is None:
            return None, "预约开始时间格式无法识别，应形如 09:30"
        if duration <= 0:
            return None, "预约耗时必须为正整数分钟"
        with store.edit(self.MODULE):
            rows = store.rows(self.MODULE)
            booking = {
                "化妆师": artist.strip(),
                "开始": format_clock(start),
                "结束": format_clock(start + duration),
                "事由": reason.strip() or "外部预约",
            }
            stored = False
            for row in rows:
                if row.get("化妆师") == booking["化妆师"] and "接妆步骤" in row:
                    row.setdefault("外部预约", []).append(booking)
                    stored = True
            if not stored:
                # 没有该化妆师的凭单时，落在占位行上，核验时按化妆师姓名统一汇总
                holder = next((row for row in rows if row.get("化妆师") == booking["化妆师"]), None)
                if holder is None:
                    holder = {
                        "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
                        "status": "已确认",
                        "pending": False,
                        "abnormal": False,
                        "化妆师": booking["化妆师"],
                        "发型设计": "",
                        "试妆日期": "",
                        "当天时间": "",
                        "礼服试穿编号": None,
                        "化妆师到店": booking["开始"],
                        "核验时刻": None,
                        "档位状态": "外部预约",
                        "登记编号": self._next_code(rows),
                        "负责人": booking["化妆师"],
                        "生效版本": "v1",
                        "备注说明": "仅登记外部占用，无接妆步骤",
                        "接妆步骤": [],
                        "外部预约": [],
                        "核验结论": None,
                    }
                    rows.append(holder)
                holder.setdefault("外部预约", []).append(booking)
            return booking, f"化妆师 {booking['化妆师']} 的外部预约已计入当班占用"

    # ------------------------------------------------------------------ 核验算法
    def _build_report(self, entry: dict[str, Any], verify_at: str | None) -> dict[str, Any]:
        arrival = parse_clock(entry.get("化妆师到店")) or 0
        moment = parse_clock(verify_at) if verify_at is not None else arrival
        fitting = store.find("dress_fitting", entry["礼服试穿编号"])
        pickup_confirmed = bool(fitting and fitting.get("取件确认时刻"))
        confirmed_pickup = (
            parse_clock(fitting.get("取件确认时刻")) if pickup_confirmed else None
        )
        # 返修通知给出的只是预计可取件时刻，不能替代取件确认本身
        eta_pickup = (
            confirmed_pickup
            if confirmed_pickup is not None
            else parse_clock(fitting.get("返修可取件")) if fitting else None
        )

        step_items: list[dict[str, Any]] = []
        cursor = moment  # 同步骤串行时，游标沿用上一个可排步骤的完工
        independent_hairstyle: list[str] = []
        dress_blocked: list[str] = []
        occupancy = self._artist_occupancy(entry["化妆师"], exclude_entry=entry["id"])

        for step in entry["接妆步骤"]:
            duration = int(step["耗时分钟"])
            earliest = max(arrival, cursor)
            blockers: list[str] = []
            dress_gate = None
            if step["需要礼服"]:
                dress_gate = eta_pickup
                if eta_pickup is not None:
                    earliest = max(earliest, eta_pickup)
                if not pickup_confirmed:
                    blockers.append(
                        "礼服取件未确认，需穿礼服的步骤不能早于取件确认开工"
                    )
            # 已排期/已开工/已完工的步骤沿用既有时间，游标只向后顺延，
            # 不会因为核验时刻晚于原计划而把它们重新排到“现在”之后。
            existing_start = parse_clock(step.get("实际开工") or step.get("计划开工"))
            if existing_start is not None:
                start = existing_start
                end = parse_clock(step.get("实际完工") or step.get("计划完工"))
                if end is None:
                    end = start + duration
                cursor = max(cursor, end)
            else:
                start = earliest
                end = earliest + duration
            # 只有必须由本人完成的步骤才受化妆师占用上限约束；
            # 能独立完成的发型部分不占当班化妆师的档位。
            conflict = None
            if step["本人完成"]:
                conflict = self._conflict_in_occupancy(
                    step["化妆师"], start, end, occupancy
                )
            if conflict is not None:
                blockers.append(
                    f"化妆师 {step['化妆师']} {conflict['开始']}-{conflict['结束']} "
                    f"有「{conflict['事由']}」，重叠时段不能再接本人工作"
                )
            feasible = not blockers
            can_start_now = (
                feasible and existing_start is None and start <= moment
            )
            if feasible and existing_start is None:
                cursor = end
            if step["独立完成"] and not step["需要礼服"]:
                independent_hairstyle.append(step["步骤"])
            if step["需要礼服"] and not pickup_confirmed:
                dress_blocked.append(step["步骤"])
            step_items.append({
                "步骤": step["步骤"],
                "耗时分钟": duration,
                "需要礼服": step["需要礼服"],
                "独立完成": step["独立完成"],
                "化妆师": step["化妆师"],
                "本人完成": step["本人完成"],
                "状态": step["状态"],
                "可兑现": feasible,
                "当前可开工": bool(can_start_now),
                "计划开工": format_clock(start) if feasible else None,
                "计划完工": format_clock(end) if feasible else None,
                "礼服卡口": format_clock(dress_gate) if dress_gate is not None else None,
                "占用冲突": conflict,
                "阻塞原因": blockers,
            })

        suggested_pickup = None
        pending_dress = [item for item in step_items if item["需要礼服"]]
        if pending_dress and eta_pickup is not None:
            suggested_pickup = format_clock(eta_pickup)
        elif pending_dress:
            suggested_pickup = "待返修通知确认"

        return {
            "核验时刻": format_clock(moment),
            "化妆师到店": format_clock(arrival),
            "礼服取件确认": format_clock(confirmed_pickup)
            if confirmed_pickup is not None else None,
            "返修预计可取件": format_clock(eta_pickup) if eta_pickup is not None else None,
            "可到位步骤": [item["步骤"] for item in step_items if item["可兑现"]],
            "当前可开工步骤": [item["步骤"] for item in step_items if item["当前可开工"]],
            "独立可做发型": independent_hairstyle,
            "礼服受限步骤": dress_blocked,
            "建议取件不早于": suggested_pickup,
            "化妆师占用区间": occupancy,
            "步骤": step_items,
        }

    def _artist_occupancy(self, artist: str, exclude_entry: int) -> list[dict[str, Any]]:
        """汇总该化妆师在所有凭单上已承担的本人工作与外部预约。"""
        intervals: list[dict[str, Any]] = []
        for row in store.rows(self.MODULE):
            for booking in row.get("外部预约", []) or []:
                if booking.get("化妆师") == artist:
                    intervals.append({
                        "化妆师": artist,
                        "开始": booking["开始"],
                        "结束": booking["结束"],
                        "事由": booking.get("事由", "外部预约"),
                        "来源": "外部预约",
                    })
            if row.get("id") == exclude_entry:
                continue
            for step in row.get("接妆步骤", []) or []:
                if step.get("化妆师") != artist or not step.get("本人完成"):
                    continue
                start = parse_clock(step.get("实际开工") or step.get("计划开工"))
                if start is None:
                    continue
                end = parse_clock(step.get("实际完工") or step.get("计划完工"))
                if end is None:
                    end = start + int(step["耗时分钟"])
                intervals.append({
                    "化妆师": artist,
                    "开始": format_clock(start),
                    "结束": format_clock(end),
                    "事由": step["步骤"],
                    "来源": f"凭单 {row.get('id')}",
                })
        intervals.sort(key=lambda item: parse_clock(item["开始"]) or 0)
        return intervals

    def _conflict_in_occupancy(
        self, artist: str, start: int, end: int, occupancy: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        for item in occupancy:
            if item["化妆师"] != artist:
                continue
            other_start = parse_clock(item["开始"])
            other_end = parse_clock(item["结束"])
            if other_start is not None and other_end is not None and overlaps(
                start, end, other_start, other_end
            ):
                return item
        return None

    def _artist_conflict(
        self, entry: dict[str, Any], step: dict[str, Any], start: int, end: int
    ) -> dict[str, Any] | None:
        if not step.get("本人完成"):
            return None
        occupancy = self._artist_occupancy(step["化妆师"], exclude_entry=entry["id"])
        # 本凭单内其他已排期的本人步骤同样计入占用
        for other in entry["接妆步骤"]:
            if other is step or other.get("化妆师") != step["化妆师"] or not other.get("本人完成"):
                continue
            other_start = parse_clock(other.get("实际开工") or other.get("计划开工"))
            if other_start is None or other["状态"] == "未开始" and other.get("计划开工") is None:
                continue
            other_end = parse_clock(other.get("实际完工") or other.get("计划完工"))
            if other_end is None:
                other_end = other_start + int(other["耗时分钟"])
            if overlaps(start, end, other_start, other_end):
                return {"事由": other["步骤"], "开始": format_clock(other_start),
                        "结束": format_clock(other_end), "来源": "本凭单"}
        return self._conflict_in_occupancy(step["化妆师"], start, end, occupancy)

    def _dress_ready(self, entry: dict[str, Any], moment: int) -> bool:
        fitting = store.find("dress_fitting", entry["礼服试穿编号"])
        if fitting is None or not fitting.get("取件确认时刻"):
            return False
        pickup = parse_clock(fitting["取件确认时刻"])
        return pickup is not None and moment >= pickup

    # ------------------------------------------------------------------ 工具
    @staticmethod
    def _find_step(entry: dict[str, Any], name: str) -> dict[str, Any] | None:
        return next((s for s in entry.get("接妆步骤", []) if s["步骤"] == name), None)

    @staticmethod
    def _next_code(rows: list[dict[str, Any]]) -> str:
        return f"MAKE-{max((int(row.get('id', 0)) for row in rows), default=0) + 1:04d}"

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)
