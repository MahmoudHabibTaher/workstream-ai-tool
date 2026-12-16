# Session handoff

**State:** 8/8 done on `main` at `202b30f`, as of 2026-12-16.

**Just landed:** WF-08 (`202b30f0d6`)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- WF-08: - `ws status` and `ws list` don't print a workstream's tier (WF-05's gotcha).
- ws-wayfind doesn't prompt the agent to check fog after a ticket's answer settles a patch (D020). A line in "Work the map" could ask for it.
