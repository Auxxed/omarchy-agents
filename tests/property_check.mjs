// Property-based tests for Usage.js (node:test).
import test from "node:test"
import assert from "node:assert/strict"
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const src = fs.readFileSync(path.join(__dirname, "..", "Usage.js"), "utf8").replace(/^\.pragma library\s*/, "")
const exported = "return {" + [...src.matchAll(/^(?:function|var) (\w+)/gm)].map(m => m[1]).join(",") + "}"
const U = new Function(src + "\n" + exported)()

test("balanceValue, limitWindows, and formatTokenCount reject null/empty/bool/Infinity/NaN", () => {
  for (const bad of [null, undefined, "", "   ", false, true, NaN, Infinity, -Infinity]) {
    assert.equal(U.balanceValue({ remaining: bad }), null)
    assert.equal(U.limitWindows({ limits: [{ label: "Weekly", percent: bad }] }).length, 0)
    assert.equal(U.formatTokenCount(bad), "0")
  }
  const b = U.balanceValue({ remaining: 10, spent: Infinity, funded: NaN })
  assert.equal(b.remaining, 10)
  assert.equal(b.spent, 0)
  assert.equal(b.funded, 0)
})

test("limitsAge handles clock rollback and sub-minute timestamps without 'now ago'", () => {
  const now = Date.parse("2026-10-19T12:00:00Z")
  // Future timestamp (clock rollback)
  assert.equal(U.limitsAge({ limitsAsOf: "2026-10-19T12:05:00Z" }, now), "now")
  // 10 seconds ago
  assert.equal(U.limitsAge({ limitsAsOf: "2026-10-19T11:59:50Z" }, now), "now")
  // 2 hours ago
  assert.equal(U.limitsAge({ limitsAsOf: "2026-10-19T10:00:00Z" }, now), "2h 0m ago")
})

test("pace invariants across random elapsed/used pairs (commit 2de615e)", () => {
  const HOUR = 3600e3
  const NOW = Date.parse("2026-10-19T12:00:00Z")
  for (let elapsedPct = 1; elapsedPct < 100; elapsedPct += 7) {
    for (let usedPct = 0; usedPct <= 100; usedPct += 10) {
      const span = 5 * HOUR
      const rem = span * (1 - elapsedPct / 100)
      const w = U.limitWindow("Session (5-hour)", usedPct / 100, new Date(NOW + rem).toISOString(), "Session")
      const p = U.pace(w, NOW)
      assert.ok(p !== null)
      assert.ok(p.expected > 0 && p.expected < 1)
      if (usedPct >= 100) {
        assert.equal(p.runsOut, true)
        assert.equal(p.runsOutMs, 0)
      } else if (elapsedPct < 20 || usedPct === 0) {
        assert.equal(p.text, "")
        assert.equal(p.runsOut, false)
      } else if (usedPct > elapsedPct) {
        assert.equal(p.runsOut, true)
        assert.ok(p.runsOutMs > 0 && p.runsOutMs < rem)
      } else {
        assert.equal(p.runsOut, false)
        assert.ok(p.leftAtReset >= 0 && p.leftAtReset <= 1)
      }
    }
  }
})
