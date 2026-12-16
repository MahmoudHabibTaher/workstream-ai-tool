"""ws audit context marks a row near when it uses 90% or more of its budget."""
from __future__ import annotations

from unittest import mock

from workstream import audit

from tests.helpers import WsTestCase


def row(role: str, used: int, budget: int = 250) -> dict:
    return {"role": role, "tokens": used, "budget": budget, "ok": used <= budget}


class NearBudgetTests(WsTestCase):
    def audit_with(self, *rows: dict) -> tuple[int, str, str]:
        with mock.patch.object(audit, "role_rows", return_value=list(rows)):
            return self.ws("audit", "context")

    def line(self, out: str, role: str) -> str:
        return next(l for l in out.splitlines() if l.startswith(role + " "))

    def test_c1_a_row_at_ninety_percent_is_near_and_passes(self) -> None:
        code, out, err = self.audit_with(row("squeezed", 225))
        self.assertEqual(code, 0, out + err)
        self.assertTrue(self.line(out, "squeezed").endswith("  near"), out)
        self.assertNotIn("over budget", err)

    def test_c2_ninety_percent_boundary_ok_near_and_over(self) -> None:
        code, out, err = self.audit_with(
            row("roomy", 224), row("squeezed", 225), row("burst", 251))
        self.assertEqual(code, 1, out + err)
        self.assertTrue(self.line(out, "roomy").endswith("  ok"), out)
        self.assertTrue(self.line(out, "squeezed").endswith("  near"), out)
        self.assertTrue(self.line(out, "burst").endswith("  OVER"), out)
        self.assertIn("over budget: burst", err)
        self.assertNotIn("roomy", err)
        self.assertNotIn("squeezed", err)
