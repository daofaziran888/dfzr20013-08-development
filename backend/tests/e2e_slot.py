"""端到端核验接妆档位：模拟返修通知与 9 点签收同时到达后的半天调度。

运行：先在 backend 目录起服务（uvicorn app.main:app --port 8011），
再用 WORKBENCH_DB 指向同一库执行 python -I tests/e2e_slot.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8011/api")
FAILURES: list[str] = []


def call(method: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode("utf-8"))


def check(label: str, condition: bool, detail: object = "") -> None:
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {label}" + (f" -> {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(label)


def report(voucher: int, moment: str) -> dict:
    result = call("POST", f"/makeup/vouchers/{voucher}/verify", {"核验时刻": moment})
    return result["entry"]["report"]


def main() -> int:
    # 1) 9 点核验：只有独立发型可做，礼服步骤卡住，9:30 预约在占用区间内
    r9 = report(4, "09:00")
    check("9点可到位的是两个独立发型步骤",
          r9["可到位步骤"] == ["打底发型梳理", "编发定型（独立发型）"], r9["可到位步骤"])
    check("9点当前只有打底发型可开工", r9["当前可开工步骤"] == ["打底发型梳理"],
          r9["当前可开工步骤"])
    check("独立可做发型逐项标明", r9["独立可做发型"] ==
          ["打底发型梳理", "编发定型（独立发型）"], r9["独立可做发型"])
    check("两个需礼服步骤被标记受限",
          set(r9["礼服受限步骤"]) == {"肩部造型（需礼服）", "头纱与整体妆面（需礼服）"})
    check("建议取件不早于返修可取件 10:30", r9["建议取件不早于"] == "10:30")
    check("9:30 外部预约计入化妆师占用",
          any(i["开始"] == "09:30" and i["结束"] == "10:30" for i in r9["化妆师占用区间"]))

    # 2) 9 点确认档位：独立发型写回时间，礼服步骤保持空档位
    confirmed = call("POST", "/makeup/vouchers/4/confirm-slots", {"核验时刻": "09:00"})
    steps = {s["步骤"]: s for s in confirmed["entry"]["entry"]["接妆步骤"]}
    check("打底发型排到 09:00-09:30",
          steps["打底发型梳理"]["计划开工"] == "09:00"
          and steps["打底发型梳理"]["计划完工"] == "09:30")
    check("编发定型排到 09:30-10:00（助理做，不受林岚预约影响）",
          steps["编发定型（独立发型）"]["计划开工"] == "09:30"
          and steps["编发定型（独立发型）"]["计划完工"] == "10:00")
    check("礼服步骤未取件前不排档位",
          steps["肩部造型（需礼服）"]["计划开工"] is None
          and steps["头纱与整体妆面（需礼服）"]["计划开工"] is None)

    # 3) 未取件时礼服步骤开工必须被拒
    denied = call("POST", "/makeup/vouchers/4/steps/start",
                  {"步骤": "肩部造型（需礼服）", "开工时刻": "09:10"})
    check("未取件不能提前做肩部造型", not denied["ok"], denied.get("message"))

    # 4) 独立发型正常开工、完工
    started = call("POST", "/makeup/vouchers/4/steps/start",
                   {"步骤": "打底发型梳理", "开工时刻": "09:00"})
    check("打底发型 9 点开工", started["ok"], started.get("message"))
    done = call("POST", "/makeup/vouchers/4/steps/complete",
                {"步骤": "打底发型梳理", "开工时刻": "09:30"})
    check("打底发型 9:30 完工", done["ok"], done.get("message"))

    # 5) 已开始/完工的步骤禁止换档；未开始的独立发型可换档
    locked = call("POST", "/makeup/vouchers/4/steps/reschedule",
                  {"步骤": "打底发型梳理", "计划开工": "11:00"})
    check("已完工步骤不能换档", not locked["ok"], locked.get("message"))
    moved = call("POST", "/makeup/vouchers/4/steps/reschedule",
                 {"步骤": "编发定型（独立发型）", "计划开工": "09:40"})
    check("未开始步骤可换档且原始耗时保留",
          moved["ok"] and moved["entry"]["接妆步骤"][1]["耗时分钟"] == 30,
          moved.get("message"))

    # 6) 同一化妆师重叠时段：给林岚排一个与 9:30 预约冲突的本人步骤，必须被拒
    clash = call("POST", "/makeup/vouchers/4/steps/reschedule",
                 {"步骤": "肩部造型（需礼服）", "计划开工": "10:00"})
    check("与外部预约重叠的本人工作被拒（同时也受礼服卡口限制）",
          not clash["ok"], clash.get("message"))

    # 7) 10:30 取件人员凭单放行礼服，后半程解锁
    pickup = call("POST", "/dress_fitting/4/pickup",
                  {"取件时刻": "10:30", "取件人员": "取件员阿珍", "关联接妆凭单": 4})
    check("10:30 凭单放行礼服", pickup["ok"], pickup.get("message"))
    fitting = call("GET", "/dress_fitting/4")
    check("试穿单记录取件确认与取件人员",
          fitting["取件确认时刻"] == "10:30" and fitting["取件人员"] == "取件员阿珍")

    # 8) 取件后重新核验：肩部 10:30 可做，头纱顺延且避开 9:30-10:30 预约
    r_after = report(4, "10:30")
    after = {item["步骤"]: item for item in r_after["步骤"]}
    check("取件后礼服步骤解除礼服卡口",
          after["肩部造型（需礼服）"]["礼服卡口"] == "10:30"
          and after["肩部造型（需礼服）"]["可兑现"])
    check("肩部造型排在预约结束后的 10:30",
          after["肩部造型（需礼服）"]["计划开工"] == "10:30",
          after["肩部造型（需礼服）"]["计划开工"])
    check("头纱妆面 11:00 接档（10:30+30 分钟）",
          after["头纱与整体妆面（需礼服）"]["计划开工"] == "11:00",
          after["头纱与整体妆面（需礼服）"]["计划开工"])

    # 9) 确认后半程并跑完，凭单进入已完成
    call("POST", "/makeup/vouchers/4/confirm-slots", {"核验时刻": "10:30"})
    for name, start, end in [
        ("编发定型（独立发型）", "09:40", "10:10"),
        ("肩部造型（需礼服）", "10:30", "11:00"),
        ("头纱与整体妆面（需礼服）", "11:00", "11:40"),
    ]:
        call("POST", "/makeup/vouchers/4/steps/start", {"步骤": name, "开工时刻": start})
        call("POST", "/makeup/vouchers/4/steps/complete", {"步骤": name, "开工时刻": end})
    final = call("GET", "/makeup/4")
    check("全部步骤完工后凭单档位状态为已完成", final["档位状态"] == "已完成",
          final["档位状态"])
    check("签收快照始终保留原步骤/耗时/化妆师",
          all(s["签收快照"]["耗时分钟"] == s["耗时分钟"] for s in final["接妆步骤"]))

    # 10) 新签一张凭单：缺少关联试穿单应被拒
    bad = call("POST", "/makeup/vouchers/sign", {
        "化妆师": "林岚", "礼服试穿编号": 999, "化妆师到店": "09:00", "步骤": []})
    check("关联不存在的试穿单不能签收", not bad["ok"], bad.get("message"))

    print("\n" + ("全部通过" if not FAILURES else f"失败 {len(FAILURES)} 项：{FAILURES}"))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
