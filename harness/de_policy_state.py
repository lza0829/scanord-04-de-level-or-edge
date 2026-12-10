# -*- coding: utf-8 -*-
"""DE 标记口径的选定与持久化。

口径（level / edge）是整份验证必须同边的选择：有效窗格、坐标校尺、
通关总页都读这里。状态落在 data/runs/de_policy_state.txt，冷启后仍贴
同一口径；翻到对面后，窄窗与宽窗两笔有效拍数整份对调。
"""

from __future__ import annotations

from pathlib import Path

from harness.de_policy_ref import EDGE, LEVEL, POLICIES

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
STATE_FILE = RUNS / "de_policy_state.txt"

# 冷启默认听电平：与 RTL 默认编译（不定义 DE_MODE_EDGE）一致。
DEFAULT_POLICY = LEVEL


def current_policy() -> str:
    RUNS.mkdir(parents=True, exist_ok=True)
    if STATE_FILE.exists():
        raw = STATE_FILE.read_text(encoding="utf-8").strip()
        if raw in POLICIES:
            return raw
    return DEFAULT_POLICY


def select_policy(policy: str) -> str:
    if policy not in POLICIES:
        raise ValueError(f"unknown policy: {policy}")
    RUNS.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(policy + "\n", encoding="utf-8")
    return policy


def flip_policy() -> str:
    return select_policy(EDGE if current_policy() == LEVEL else LEVEL)
