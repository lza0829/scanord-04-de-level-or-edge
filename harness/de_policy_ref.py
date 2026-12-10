# -*- coding: utf-8 -*-
"""DE 标记两听（电平 / 进入沿）的周期级参考模型。

本模块不读 RTL，只用与 timing_params.vh 同口径的整数参数，逐拍重建
扫描状态机，给出每种口径下的有效标记与坐标，供夹具/合取对照：

- 听电平（level）：窗内每拍标记有效，有效拍数 == 窗面积；
- 听进入沿（edge）：仅每条有效行的入口拍有效，有效拍数 == 有效行数，
  远小于窗面积；
- 两听都保证窗外不谎称有效、窗外坐标归零、窗内坐标零基；
- 同一窄/宽窗样本上两听有效拍数相反，翻面后整份对调。

冷启口径由 harness/de_policy_state.py 持久化，模型本身无隐式状态。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

# 与 rtl/timing_params.vh 默认参数一致。
DEFAULT_PARAMS: dict[str, int] = {
    "h_sync": 4,
    "h_back": 3,
    "h_active": 16,
    "h_front": 2,
    "v_sync": 2,
    "v_back": 2,
    "v_active": 8,
    "v_front": 1,
}

LEVEL = "level"
EDGE = "edge"
POLICIES = (LEVEL, EDGE)


@dataclass(frozen=True)
class Timing:
    h_sync: int
    h_back: int
    h_active: int
    h_front: int
    v_sync: int
    v_back: int
    v_active: int
    v_front: int

    @property
    def h_total(self) -> int:
        return self.h_sync + self.h_back + self.h_active + self.h_front

    @property
    def v_total(self) -> int:
        return self.v_sync + self.v_back + self.v_active + self.v_front

    @property
    def h0(self) -> int:
        return self.h_sync + self.h_back

    @property
    def v0(self) -> int:
        return self.v_sync + self.v_back

    @property
    def window_area(self) -> int:
        return self.h_active * self.v_active

    @classmethod
    def from_book(cls, book: dict[str, str]) -> "Timing":
        def i(k: str) -> int:
            return int(book[k])

        return cls(
            h_sync=i("h_sync"),
            h_back=i("h_back"),
            h_active=i("h_active"),
            h_front=i("h_front"),
            v_sync=i("v_sync"),
            v_back=i("v_back"),
            v_active=i("v_active"),
            v_front=i("v_front"),
        )

    @classmethod
    def default(cls) -> "Timing":
        return cls(**DEFAULT_PARAMS)


@dataclass(frozen=True)
class Beat:
    h: int
    v: int
    in_window: bool
    is_entry: bool
    de_level: bool
    de_edge: bool
    pix_x: int
    pix_y: int


def classify(t: Timing, h: int, v: int) -> Beat:
    """单拍几何判定，等价于 active_window.v 的组合逻辑。"""
    h_active = t.h0 <= h < t.h0 + t.h_active
    v_active = t.v0 <= v < t.v0 + t.v_active
    in_window = h_active and v_active
    is_entry = in_window and h == t.h0
    pix_x = (h - t.h0) if in_window else 0
    pix_y = (v - t.v0) if in_window else 0
    return Beat(
        h=h,
        v=v,
        in_window=in_window,
        is_entry=is_entry,
        de_level=in_window,
        de_edge=is_entry,
        pix_x=pix_x,
        pix_y=pix_y,
    )


def frame_beats(t: Timing):
    """整帧逐拍，顺序与 h_beam/v_beam 计数一致。"""
    for v in range(t.v_total):
        for h in range(t.h_total):
            yield classify(t, h, v)


def active_count(t: Timing, policy: str) -> int:
    if policy == LEVEL:
        return t.window_area
    if policy == EDGE:
        return t.v_active
    raise ValueError(f"unknown policy: {policy}")


def evaluate(t: Timing, policy: str) -> dict:
    """整帧核对，返回该口径下的账本与所有违规。"""
    if policy not in POLICIES:
        raise ValueError(f"unknown policy: {policy}")
    expect = active_count(t, policy)
    active = 0
    outside_claims = 0
    inside_inactive = 0
    entry_misses = 0
    entry_extra = 0
    blank_nonzero = 0
    oob_coords = 0
    for b in frame_beats(t):
        de = b.de_level if policy == LEVEL else b.de_edge
        if de:
            active += 1
            if not b.in_window:
                outside_claims += 1
            if policy == EDGE and b.in_window and not b.is_entry:
                entry_extra += 1
        elif b.in_window:
            inside_inactive += 1
        if b.is_entry and not de:
            entry_misses += 1
        if not b.in_window and (b.pix_x != 0 or b.pix_y != 0):
            blank_nonzero += 1
        if b.in_window and (b.pix_x >= t.h_active or b.pix_y >= t.v_active):
            oob_coords += 1

    violations = []
    if active != expect:
        violations.append(f"active={active} expect={expect}")
    if outside_claims:
        violations.append(f"outside_claims={outside_claims}")
    if blank_nonzero:
        violations.append(f"blank_nonzero={blank_nonzero}")
    if oob_coords:
        violations.append(f"oob_coords={oob_coords}")
    if policy == EDGE:
        if entry_misses:
            violations.append(f"entry_misses={entry_misses}")
        if entry_extra:
            violations.append(f"entry_extra={entry_extra}")
        if not active < t.window_area:
            violations.append("edge count not below window area")
        if inside_inactive != t.window_area - t.v_active:
            violations.append("in-window inactive beats mismatch")
    else:
        if inside_inactive != 0:
            violations.append("level listening has inactive in-window beats")

    return {
        "policy": policy,
        "active_beats": active,
        "expect": expect,
        "window_area": t.window_area,
        "entry_rows": t.v_active,
        "outside_claims": outside_claims,
        "blank_nonzero": blank_nonzero,
        "violations": violations,
        "ok": not violations,
    }


def both_ledgers(t: Timing) -> dict:
    """同一窗样本上两听账本：有效拍数必须相反（面积 vs 行数）。"""
    level = evaluate(t, LEVEL)
    edge = evaluate(t, EDGE)
    opposite = (
        level["active_beats"] == t.window_area
        and edge["active_beats"] == t.v_active
        and level["active_beats"] != edge["active_beats"]
        and edge["active_beats"] < t.window_area
    )
    return {
        "level": level,
        "edge": edge,
        "opposite": opposite,
        "ok": level["ok"] and edge["ok"] and opposite,
    }


def _selftest() -> int:
    t = Timing.default()
    ledgers = both_ledgers(t)
    assert ledgers["ok"], ledgers
    assert ledgers["level"]["active_beats"] == 128
    assert ledgers["edge"]["active_beats"] == 8
    # 翻面即对调。
    narrow = Timing(4, 3, 12, 2, 2, 2, 6, 1)
    wide = Timing(4, 3, 20, 2, 2, 2, 10, 1)
    for sample in (narrow, wide):
        d = both_ledgers(sample)
        assert d["ok"], d
        # 同一样本两听相反；窄宽两样本都跟同一听边。
        assert d["level"]["active_beats"] == sample.window_area
        assert d["edge"]["active_beats"] == sample.v_active
    # 邻路隔离：两份独立账本互不串写。
    a = evaluate(narrow, EDGE)
    b = evaluate(wide, EDGE)
    assert a["active_beats"] == 6 and b["active_beats"] == 10
    print("DE_REF_SELFTEST_PASS default_level=128 default_edge=8")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DE marker policy reference")
    parser.add_argument("--runner", action="store_true", help="run self-test")
    args = parser.parse_args()
    if args.runner:
        raise SystemExit(_selftest())
    raise SystemExit(_selftest())
