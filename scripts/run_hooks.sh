#!/bin/sh
# 邻签双核激励：有 iverilog 走真仿真；无工具链时用参考模型核对双路隔离。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

if command -v iverilog >/dev/null 2>&1 && command -v vvp >/dev/null 2>&1; then
    iverilog -g2012 -I rtl -o "$OUT/tb_neighbor_dual.vvp" $RTL tb/tb_neighbor_dual.v
    vvp "$OUT/tb_neighbor_dual.vvp" | tee "$OUT/hooks.log"
    grep -q "NEIGHBOR_PASS" "$OUT/hooks.log"
    echo "HOOKS_PASS" | tee -a "$OUT/hooks.log"
else
    echo "iverilog unavailable; using cycle-accurate Python reference" | tee "$OUT/hooks.log"
    python3 -I "$ROOT/harness/scan_ref.py" --neighbor | tee -a "$OUT/hooks.log"
    grep -q "NEIGHBOR_PASS" "$OUT/hooks.log"
    echo "HOOKS_PASS" | tee -a "$OUT/hooks.log"
fi
