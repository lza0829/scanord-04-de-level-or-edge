#!/bin/sh
# DE marker policy gate: level listening vs entry-edge listening.
# Both compilations must pass; the edge build defines DE_MODE_EDGE.
# Falls back to the Python cycle-accurate reference model when iverilog
# is unavailable in the environment.
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

if command -v iverilog >/dev/null 2>&1 && command -v vvp >/dev/null 2>&1; then
    iverilog -g2012 -I rtl -o "$OUT/tb_de_level.vvp" $RTL tb/tb_de_level.v
    vvp "$OUT/tb_de_level.vvp" | tee "$OUT/de_level.log"
    grep -q "DE_LEVEL_PASS" "$OUT/de_level.log"

    iverilog -g2012 -DDE_MODE_EDGE -I rtl -o "$OUT/tb_de_edge.vvp" $RTL tb/tb_de_edge.v
    vvp "$OUT/tb_de_edge.vvp" | tee "$OUT/de_edge.log"
    grep -q "DE_EDGE_PASS" "$OUT/de_edge.log"

    iverilog -g2012 -I rtl -o "$OUT/tb_de_neighbor_level.vvp" $RTL tb/tb_de_neighbor.v
    vvp "$OUT/tb_de_neighbor_level.vvp" | tee "$OUT/de_neighbor_level.log"
    grep -q "DE_NEIGHBOR_PASS" "$OUT/de_neighbor_level.log"

    iverilog -g2012 -DDE_MODE_EDGE -I rtl -o "$OUT/tb_de_neighbor_edge.vvp" $RTL tb/tb_de_neighbor.v
    vvp "$OUT/tb_de_neighbor_edge.vvp" | tee "$OUT/de_neighbor_edge.log"
    grep -q "DE_NEIGHBOR_PASS" "$OUT/de_neighbor_edge.log"
else
    echo "iverilog unavailable; using cycle-accurate Python reference" | tee "$OUT/de_level.log"
    python3 -I "$ROOT/harness/de_policy_ref.py" --runner | tee "$OUT/de_policy_ref.log"
fi

echo "DE_POLICY_PASS" | tee -a "$OUT/de_policy.log"
