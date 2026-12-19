# Four concepts and a recommendation

Open [previews/index.html](previews/index.html) in a browser. Concept names are working labels, not product names.

## Comparison

| | A. Redline | B. Relay | C. Case file | D. The Desk |
|---|---|---|---|---|
| Philosophy | The deal is a document; advice is an edit to it | Every stall is someone's unmade move | Test explanations against evidence before acting | Show the gap, propose the move, keep the manager in charge |
| Navigation | Deal index, one document each | Party lanes, then a deal chain | Search-first, then case tabs | Four fixed workspaces and a ranked queue |
| Information architecture | Clauses, margin notes, history | Actors, waits, dependencies | Hypotheses by evidence matrix | Queue, deal, decision, lab |
| Visual hierarchy | Disputed clause first | Longest wait first | Strongest hypothesis column first | Term gap first, then action, then record |
| Typography | Serif document, sans controls | Sans, compact | Sans grid, serif quotes | Sans for system, serif only for words someone actually said |
| Colour | Red struck, green inserted | Party colour per lane | Green supports, red contradicts | Colour means who (brand, creator) or whether (block, warn, pass) |
| Components | Clause, redline, margin note | Lane, wait bar, chain | Matrix, evidence row | Term gap, record, ranked actions, diff |
| Interaction | Accept or edit a change | Pick a party, chase | Mark, filter, settle | Queue keys, select, approve, reject with reason |
| Motion | Strike and insert once on change | Bars shorten when a party moves | None | One marker movement when a new fact closes a gap |
| Accessibility | `del`/`ins` need spoken labels | Timeline needs a list equivalent | Real table, strong | Shape, word and position carry meaning; gap has a text alternative |
| Distinctive | Adaptation reads as a redline | "Whose move" in one glance | Uncertainty made explicit | The disagreement is visible in three lines |
| Trade-off | Weak for silence, payment, scheduling stalls | Treats waiting as the cause; drifts toward a kanban board | Slow and demanding for daily use | Needs per-party term positions; non-term stalls need their own lens |
| Build effort | Medium to high (text diffing) | Medium | Medium; needs data the contracts lack | Medium; one custom component |

## My assessment (judgment, not measurement; 1 to 5)

| Criterion | A | B | C | D |
|---|---|---|---|---|
| Useful to a manager on a busy day | 3 | 4 | 2 | 5 |
| Adaptation visible to a judge in seconds | 4 | 2 | 3 | 5 |
| Covers all ten blocker types | 2 | 3 | 4 | 4 |
| Buildable on today's contracts | 3 | 3 | 2 | 4 |
| Looks unlike a generic dashboard | 5 | 3 | 4 | 4 |

## Recommendation: D, The Desk

Why:

1. It answers each workspace question on the first screen, and the demo path is one line: queue, gap, decision, new reply, changed ranking.
2. The term gap makes the signature scenario legible without narration. It also shows what is **not** the problem: the fee already clears the floor.
3. It fits the proposal's direction (editorial, evidence-first, no gradient cards) and the research findings.

Borrow from the others, only if time allows: A's redline for the draft preview, B's dependency chain on the deal page, C's matrix as an "inspect the reasoning" drawer.

### How D handles stalls that are not about terms

The canvas swaps its lead lens by the primary blocker. Frame, navigation and record stay put.

| Primary blocker | Lead lens |
|---|---|
| Usage, exclusivity, compensation, budget | Term gap |
| Silence, scheduling | Waiting timeline: last touch per party, cadence cap, deadlines |
| Missing information, insufficient evidence | Question list: what is unknown, who can answer, the ask |
| Contract, legal, internal approval, payment | Dependency chain with owner and due date |

The prototype shows only the term lens. The other three are specified, not built.
