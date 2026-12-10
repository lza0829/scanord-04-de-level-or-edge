# -*- coding: utf-8 -*-
"""有效窗两听观测页：电平 vs 进入沿。

同一份窄窗/宽窗样本在两听下的有效拍数必须相反；两听都不允许窗外谎称
有效。选定口径后，有效窗格、坐标校尺、通关总页都贴同一标记口径，
翻面则窄窗与宽窗两笔有效拍数整份对调，冷启后仍保持所选口径。
"""

from __future__ import annotations

from pathlib import Path

from harness import de_policy_ref as ref
from harness import de_policy_state as state
from harness import timing_table

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"

# 窄窗与宽窗各取一份代表性夹具，两笔账都必须跟同一听边。
NARROW = "narrow_active"
WIDE = "wide_active"
# 专门的沿/电平探针夹具。
EDGE_PROBE = "de_edge_probe"
LEVEL_PROBE = "de_level_probe"

NARROW_WIDE = (NARROW, WIDE)


def _timing(name: str) -> ref.Timing:
    return ref.Timing.from_book(timing_table.read_book(name))


def sample_ledger(name: str) -> dict:
    t = _timing(name)
    ledgers = ref.both_ledgers(t)
    book = timing_table.read_book(name)
    return {
        "name": name,
        "title": book.get("title", name),
        "h_total": t.h_total,
        "v_total": t.v_total,
        "window_area": t.window_area,
        "entry_rows": t.v_active,
        "level_beats": ledgers["level"]["active_beats"],
        "edge_beats": ledgers["edge"]["active_beats"],
        "level_ok": ledgers["level"]["ok"],
        "edge_ok": ledgers["edge"]["ok"],
        "opposite": ledgers["opposite"],
    }


def _check_consistency() -> list[str]:
    """跨样本/跨口径不变项核对，返回违规描述列表。"""
    problems: list[str] = []
    ledgers_by_name: dict[str, dict] = {}
    for name in NARROW_WIDE:
        s = sample_ledger(name)
        ledgers_by_name[name] = s
        if not s["level_ok"]:
            problems.append(f"{name} 电平听存在违规")
        if not s["edge_ok"]:
            problems.append(f"{name} 沿听存在违规")
        if not s["opposite"]:
            problems.append(f"{name} 两听有效拍数不相反")
        # 两听下窗外都不得谎称有效（evaluate 已核，这里再取结论）。
        t = _timing(name)
        for policy in ref.POLICIES:
            r = ref.evaluate(t, policy)
            if r["outside_claims"] != 0 or r["blank_nonzero"] != 0:
                problems.append(f"{name} {policy} 窗外谎称/坐标未归零")

    narrow = ledgers_by_name[NARROW]
    wide = ledgers_by_name[WIDE]
    # 宽窗不得改口：两样本都必须是 level=面积、edge=行数。
    if narrow["level_beats"] != narrow["window_area"]:
        problems.append("窄窗未贴电平听（应等于窗面积）")
    if wide["level_beats"] != wide["window_area"]:
        problems.append("宽窗改口，未贴同一电平听边")
    if narrow["edge_beats"] != narrow["entry_rows"]:
        problems.append("窄窗沿听未只留入口拍")
    if wide["edge_beats"] != wide["entry_rows"]:
        problems.append("宽窗沿听改口，未跟同一听边")

    # 探针夹具账与所选标记口径一致。
    for probe, policy in ((EDGE_PROBE, ref.EDGE), (LEVEL_PROBE, ref.LEVEL)):
        t = _timing(probe)
        r = ref.evaluate(t, policy)
        if not r["ok"]:
            problems.append(f"{probe} 与 {policy} 口径不符")

    # 邻路账不串：两份账本各自独立取自本夹具几何，互不覆盖。
    # 重新独立计算一次，结果必须与上面保存的账完全一致（无串写痕迹）。
    n_recompute = ref.evaluate(_timing(NARROW), ref.EDGE)["active_beats"]
    w_recompute = ref.evaluate(_timing(WIDE), ref.EDGE)["active_beats"]
    if n_recompute != narrow["edge_beats"] or w_recompute != wide["edge_beats"]:
        problems.append("邻路有效窗账被串写")
    if narrow["name"] == wide["name"]:
        problems.append("邻路夹具身份冲突")
    return problems


def policy_view() -> dict:
    policy = state.current_policy()
    problems = _check_consistency()
    rows = []
    for name in NARROW_WIDE:
        s = sample_ledger(name)
        chosen = s["level_beats"] if policy == ref.LEVEL else s["edge_beats"]
        rows.append([
            s["title"],
            s["window_area"],
            s["entry_rows"],
            s["level_beats"],
            s["edge_beats"],
            chosen,
        ])
    ok = not problems
    lines = [
        f"当前口径：{'听电平（窗内整段常亮）' if policy == ref.LEVEL else '听进入沿（仅入口一拍）'}",
        "听电平：窗内每拍有效，有效拍数=窗面积。",
        "听进入沿：仅每条有效行入口拍有效，有效拍数=有效行数，远小于窗面积。",
        "同一窄窗样本两听有效拍数相反；宽窗跟同一听边，不改口。",
        "两听下窗外都不得谎称有效；邻路有效窗账不串。",
        "翻面后窄窗与宽窗两笔有效拍数整份对调；冷启仍贴同一口径。",
    ]
    lines.extend(f"违规：{p}" for p in problems)
    return {
        "title": "有效窗两听",
        "summary": "两听账本相反且窗外无谎称" if ok else "两听核对存在违规",
        "lines": lines,
        "table": {
            "headers": ["样本", "窗面积", "入口行数", "电平听有效拍", "沿听有效拍", "当前口径取值"],
            "rows": rows,
        },
        "ok": ok,
    }


def select_view(policy: str) -> dict:
    state.select_policy(policy)
    return policy_view()


def flip_view() -> dict:
    state.flip_policy()
    return policy_view()


def chosen_active_beats(name: str) -> int:
    """供有效窗格/坐标校尺/通关总页贴同一口径取数。"""
    s = sample_ledger(name)
    policy = state.current_policy()
    return s["level_beats"] if policy == ref.LEVEL else s["edge_beats"]


def gate_ok() -> bool:
    return policy_view()["ok"]
