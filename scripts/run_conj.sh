#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

sh scripts/run_sim.sh
sh scripts/run_mid.sh
sh scripts/run_porch.sh
sh scripts/run_synth.sh
sh scripts/run_dual.sh
sh scripts/run_batch.sh
sh scripts/run_de_policy.sh
python3 -c "from harness import suite; raise SystemExit(0 if suite.run_suite()['ok'] else 1)"

grep -q "SIM_SUITE_PASS" "$OUT/sim.log"
grep -q "XY_PASS" "$OUT/xy.log"
grep -q "MID_PASS" "$OUT/mid.log"
grep -q "PORCH_PASS" "$OUT/porch.log"
grep -Eq "SYNTH_PASS|LATCH_LINT_PASS" "$OUT/synth.log"
grep -q "DUAL_PASS" "$OUT/dual.log"
grep -q "BATCH_PASS" "$OUT/batch.log"
grep -q "DE_POLICY_PASS" "$OUT/de_policy.log"

echo "ALL_CONJ_PASS"
