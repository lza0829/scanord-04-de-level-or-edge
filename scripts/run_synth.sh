#!/bin/sh
# 综合净室：有 yosys 走真综合；无工具链时回落到 RTL 静态锁存审查。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

if command -v yosys >/dev/null 2>&1; then
yosys -Q -p "
  read_verilog -I rtl $RTL
  hierarchy -check -top scan_core
  proc; opt; fsm; opt; memory; opt
  check -assert
  stat
" 2>&1 | tee "$OUT/synth.log"

if grep -E '\$_DLATCH|\$dlatch' "$OUT/synth.log" >/dev/null 2>&1; then
  echo "SYNTH_FAIL latch_markers_present" | tee -a "$OUT/synth.log"
  exit 1
fi

if grep -Ei 'inferred latch|latches were inferred' "$OUT/synth.log" >/dev/null 2>&1; then
  echo "SYNTH_FAIL inferred_latch_wording" | tee -a "$OUT/synth.log"
  exit 1
fi

echo "SYNTH_PASS no_latch_markers" | tee -a "$OUT/synth.log"
else
  echo "yosys unavailable; falling back to static latch lint" | tee "$OUT/synth.log"
  python3 -I "$ROOT/harness/latch_lint.py" | tee -a "$OUT/synth.log"
  grep -q "LATCH_LINT_PASS" "$OUT/synth.log"
fi
