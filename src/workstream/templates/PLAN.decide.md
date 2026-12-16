# {{TITLE}}: map

**Immutable once approved.** A ticket is resolved by a decision in `DECISIONS.md`, and so is fog that graduates into a ticket or is ruled out of scope.

Written {{DATE}} against `{{INTEGRATION}}` at `{{BASE}}`.

## Destination

{{DESTINATION: where the map leads: the decision or spec it ends in, and which of ws-epic, ws-feature or ws-plan it hands off to.}}

**Outcome:** {{SUMMARY}}

## Notes

{{NOTES: what is already known, with sources and file:line, so tickets don't redo it.}}

## Not yet specified

{{FOG: one `### F1: <one line>` heading per patch of fog: what isn't known well enough to ticket yet. A patch graduates into a ticket only through `ws add --because <Dnnn>`, a decision naming it, and the ticket cites the patch in `findings`.}}

## Out of scope

{{NON_GOALS: what this map deliberately does not decide.}}

## Tickets

{{TICKET_TABLE: id, kind (research, prototype, grilling or task), title, blocked by. Grilling and prototype tickets list requires user, so run in the foreground.}}
