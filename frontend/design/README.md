# W6 handoff: product experience and frontend

Status: design proposal, awaiting review. No application code yet. Everything shown is mock data; nothing is connected, sent or measured.

## Look first

1. [previews/index.html](previews/index.html): the four concepts.
2. [previews/desk.html](previews/desk.html): the recommended one, clickable. Press **Play brand reply** to see the recommendation change.

## Documents

| File | Contents |
|---|---|
| [01-research.md](01-research.md) | Findings, sources, what they changed |
| [02-concepts.md](02-concepts.md) | Four concepts, scoring, recommendation |
| [03-experience-spec.md](03-experience-spec.md) | Journeys, IA, adaptivity, components, interaction, accessibility, responsive |
| [04-implementation-plan.md](04-implementation-plan.md) | Structure, order of work, contract gaps, fixture problems |

## Ready to build now

Shell and tokens, generated types, fixture data source, `StatusTag`, `EvidenceQuote`, `EventRecord`, action ranking, policy checks, approval dialog. All of these fit the published contracts.

## Waiting on someone

| Needs | From |
|---|---|
| Approve concept D (or pick another) | Adam and ChatGPT |
| Product name; `workstreams.json` also gives W10 the visual direction, so confirm who decides it | Adam |
| Current-decision lookup, diffs, per-party term positions | W0, W1, W5 |
| A feedback case that changes the ranking | W2 |

## Checked

In the Desk prototype: all four workspaces, the scripted reply, approve, blocked actions, Escape on the dialog, arrow keys on the tabs, no horizontal page overflow at a narrow width, no console errors. The other three concepts were checked by eye at desktop width. Not done: screen reader testing, zoom testing, user testing.

## What is real and what is invented

- From W0 fixtures: the Maya Chen deal, its five events, blockers, scores and weights.
- Computed in the page: the quote check and the weight-update scores.
- Invented and labelled: the brand reply, its ranking and re-diagnosis, draft messages, two queue rows, the lab's empty benchmark.
- Changed: two real brand names are replaced with fictional ones.
