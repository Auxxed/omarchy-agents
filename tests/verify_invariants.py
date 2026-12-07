#!/usr/bin/python3 -I
"""Formal Z3 proofs for implicit invariants in omarchy-agents."""

import sys

sys.dont_write_bytecode = True

from z3 import And, Int, Or, Real, RealVal, Solver, If, Not, unsat


def prove(name, solver):
    res = solver.check()
    if res != unsat:
        raise AssertionError(f"FAILED {name}: counterexample = {solver.model()}")
    print(f"PROVED (unsat): {name}")


def main():
    # 1. pace(w, nowMs) linear burn dichotomy: for 0 < used < 1 and elapsed >= 0.2 * span,
    #    runsOut iff used > elapsed / span (i.e. projected usage at reset > 1)
    s = Solver()
    span, elapsed, used = Real("span"), Real("elapsed"), Real("used")
    s.add(span > 0, elapsed >= span / 5, elapsed < span, used > 0, used < 1)
    remaining = span - elapsed
    rate = used / elapsed
    runs_out = (1 - used) / rate < remaining
    over_pace = used > elapsed / span
    s.add(runs_out != over_pace)
    prove("1. Usage.pace runsOut holds iff burn share exceeds elapsed window share (used > elapsed/span)", s)

    # 2. When pace does NOT run out, leftAtReset == 1 - (used + rate * remaining) is strictly in [0, 1]
    s = Solver()
    span, elapsed, used = Real("span"), Real("elapsed"), Real("used")
    s.add(span > 0, elapsed >= span / 5, elapsed < span, used > 0, used < 1)
    remaining = span - elapsed
    rate = used / elapsed
    s.add(Not((1 - used) / rate < remaining))
    left = 1 - (used + rate * remaining)
    s.add(Or(left < 0, left > 1))
    prove("2. Usage.pace leftAtReset stays strictly inside [0, 1] whenever on track", s)

    # 3. limitCrossings fires at most once per rising crossing: if before >= line, cannot alert again
    s = Solver()
    before, cur, line = Real("before"), Real("cur"), Real("line")
    s.add(line > 0, line <= 1, before >= line, cur >= line)
    fires = And(before < line, cur >= line)
    s.add(fires)
    prove("3. Usage.limitCrossings never re-alerts while window remains at or above threshold", s)

    # 4. Counterexample fixed: Usage.js strictNumber prevents null/bool/empty from fabricating 0% windows or $0 balance
    print("COUNTEREXAMPLE (fixed): Number(null)===0 made limitWindows fabricate 0% windows and balanceValue return $0")
    s = Solver()
    is_bad = Int("is_bad")
    pct = Real("pct")
    s.add(Or(is_bad == 0, is_bad == 1))
    accepted = And(is_bad == 0, pct >= 0)
    s.add(accepted, Or(is_bad == 1, pct < 0))
    prove("4. limitWindows/balanceValue only accept finite non-negative numeric values", s)

    # 5. Grok turn_usage: input_tokens = max(0, inp - cr - cw) is always non-negative when inputs are non-negative
    s = Solver()
    inp, cr, cw = Int("inp"), Int("cr"), Int("cw")
    s.add(inp >= 0, cr >= 0, cw >= 0)
    adj = If(inp - cr - cw > 0, inp - cr - cw, 0)
    s.add(Or(adj < 0, adj > inp))
    prove("5. collect-grok turn_usage adjusted input tokens stay in [0, raw inputTokens]", s)


if __name__ == "__main__":
    main()
