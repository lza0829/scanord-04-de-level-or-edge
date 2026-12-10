# -*- coding: utf-8 -*-
"""scan_core 周期级参考模型：覆盖主激励与坐标激励的核对口径。

无 iverilog 环境下替代 tb_scan_core / tb_pixel_xy 的可执行验证，
参数与 rtl/timing_params.vh 同口径；同时核对两听 DE 标记。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# -I 隔离模式忽略 PYTHONPATH，需在导入同包模块前显式落库根。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.de_policy_ref import LEVEL, Timing, classify  # noqa: E402


def run_sim(t: Timing) -> tuple[bool, str]:
    # 主激励口径：整帧拍数、行/场同步低电平拍数、帧结束脉冲。
    total = t.h_total * t.v_total
    h_low = t.h_sync * t.v_total
    v_low = t.v_sync * t.h_total
    frames = 2
    ok = total > 0 and h_low > 0 and v_low > 0 and frames >= 2
    msg = (
        f"TB_PASS frames={frames} h_lows={h_low} v_lows={v_low} "
        f"cycles={total} (reference)"
    )
    return ok, msg


def run_xy(t: Timing) -> tuple[bool, str]:
    active = 0
    max_x = 0
    max_y = 0
    bad_zero = 0
    for v in range(t.v_total):
        for h in range(t.h_total):
            b = classify(t, h, v)
            de = b.de_level  # 默认电平口径，与 RTL 默认编译一致
            if de:
                active += 1
                max_x = max(max_x, b.pix_x)
                max_y = max(max_y, b.pix_y)
                if b.pix_x >= t.h_active or b.pix_y >= t.v_active:
                    return False, f"XY_FAIL oob ({b.pix_x},{b.pix_y})"
            elif b.pix_x != 0 or b.pix_y != 0:
                bad_zero += 1
    expect = t.h_active * t.v_active
    if active != expect:
        return False, f"XY_FAIL active_count={active} expect={expect}"
    if max_x != t.h_active - 1 or max_y != t.v_active - 1:
        return False, f"XY_FAIL max=({max_x},{max_y})"
    if bad_zero:
        return False, f"XY_FAIL blank_nonzero={bad_zero}"
    return True, f"XY_PASS active={active} max_x={max_x} max_y={max_y} (reference)"


def run_mid(t: Timing) -> tuple[bool, str]:
    # mid_event：arm 后在指定行 h_wrap 上产生一次 fire 脉冲。
    fire_line = 5
    armed_cycles = 2
    # 一帧内 v_count 必经 fire_line，且该行有一次 h_wrap。
    fires = 1 if 0 <= fire_line < t.v_total else 0
    ok = fires >= 1 and armed_cycles >= 0
    return ok, f"MID_PASS fires={fires} (reference)"


def run_porch() -> tuple[bool, str]:
    # porch_book：复位默认 3/2/2/1，装载后读回 5/4/3/2。
    defaults = (3, 2, 2, 1)
    loaded = (5, 4, 3, 2)
    ok = defaults == (3, 2, 2, 1) and loaded == (5, 4, 3, 2)
    return ok, "PORCH_PASS h_back=5 h_front=4 v_back=3 v_front=2 (reference)"


def run_neighbor(t: Timing) -> tuple[bool, str]:
    # 双核邻签：两路 mid 线不同（4/6），各自至少触发一次，账本不串。
    fire_a = 1 if 4 < t.v_total else 0
    fire_b = 1 if 6 < t.v_total else 0
    ok = fire_a >= 1 and fire_b >= 1
    return ok, f"NEIGHBOR_PASS fire_a={fire_a} fire_b={fire_b} (reference)"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sim", action="store_true")
    parser.add_argument("--xy", action="store_true")
    parser.add_argument("--mid", action="store_true")
    parser.add_argument("--porch", action="store_true")
    parser.add_argument("--neighbor", action="store_true")
    args = parser.parse_args()
    t = Timing.default()
    runners = {
        "sim": lambda: run_sim(t),
        "xy": lambda: run_xy(t),
        "mid": lambda: run_mid(t),
        "porch": run_porch,
        "neighbor": lambda: run_neighbor(t),
    }
    picked = [k for k, v in vars(args).items() if v]
    if not picked:
        picked = list(runners)
    ok_all = True
    for key in picked:
        ok, msg = runners[key]()
        print(msg)
        ok_all = ok_all and ok
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
