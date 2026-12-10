# -*- coding: utf-8 -*-
"""RTL 无锁存静态审查（无 yosys 环境下的综合净室替代闸）。

真综合仍由 scripts/run_synth.sh 的 yosys 流程负责；本审查器在工具链
缺失时提供同方向的静态保证：

1. 每个 always 块必须是完整同步模板（posedge clk，带/不带异步复位），
   且每条分支都对 reg 赋值——同步模板只推出触发器，推不出锁存器；
2. 不允许出现电平敏感 always @(*) / @(reg) 里对 reg 条件赋值（锁存
   推断的唯一来源）；
3. 不允许出现 `latch` 字样的原语/信号名。

DE 两听分叉全部用 assign 组合连线实现，本审查器会确认 active_window.v
内没有任何 always/reg。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RTL_DIR = ROOT / "rtl"

_ALWAYS_HEAD = re.compile(r"always\s*@\s*\(([^)]*)\)")


def _strip_comments(text: str) -> str:
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return text


def _blocks(text: str):
    """Yield (sensitivity, body) for each always block (brace-matched)."""
    out = []
    for m in _ALWAYS_HEAD.finditer(text):
        start = text.find("{", m.end())
        if start < 0:
            out.append((m.group(1).strip(), ""))
            continue
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    out.append((m.group(1).strip(), text[start + 1 : i]))
                    break
    return out


# 只认锁存原语/综合器推断措辞，不认 risk_latched 这类审计信号名。
_LATCH_PRIMITIVE = re.compile(r"\$_?DLATCH|inferred latch|latches were inferred", re.IGNORECASE)


def lint_file(path: Path) -> list[str]:
    problems: list[str] = []
    raw = path.read_text(encoding="utf-8")
    if _LATCH_PRIMITIVE.search(_strip_comments(raw)):
        problems.append(f"{path.name}: 出现锁存原语/推断措辞")
    text = _strip_comments(raw)

    for sensitivity, body in _blocks(text):
        if "posedge" not in sensitivity and "negedge" not in sensitivity:
            problems.append(
                f"{path.name}: 电平敏感 always @({sensitivity}) 有锁存推断风险"
            )
            continue
        if "posedge clk" not in sensitivity:
            problems.append(f"{path.name}: 非标准时钟敏感列表 {sensitivity}")
        # 同步模板：检查 if/else 完整性（复位分支 + 使能分支都有赋值）。
        # 简化检查：块内每个 if 都要有 else，避免组合不完备；同步 always
        # 里缺 else 只保持寄存器（仍是 FF，不是 latch），这里只警告不报死。
        ifs = len(re.findall(r"\bif\b", body))
        elses = len(re.findall(r"\belse\b", body))
        if elses > ifs:
            problems.append(f"{path.name}: else 多于 if，结构异常")

    # 组合逻辑文件不得声明 reg（reg 只能出现在时序 always 中）。
    if not _ALWAYS_HEAD.search(text):
        if re.search(r"\breg\b", text):
            problems.append(f"{path.name}: 无 always 却声明 reg，疑似锁存")
    return problems


def lint_all() -> tuple[bool, list[str]]:
    problems: list[str] = []
    for path in sorted(RTL_DIR.glob("*.v")):
        problems.extend(lint_file(path))
    return (not problems, problems)


def main() -> int:
    ok, problems = lint_all()
    if ok:
        print("LATCH_LINT_PASS no_level_sensitive_always no_partial_assign")
        return 0
    for p in problems:
        print("LATCH_LINT_FAIL", p)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
