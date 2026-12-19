# W6 research findings

Desk research, 2026-12-18. No talent manager was interviewed and nothing was usability tested. Vendor feature claims are the vendor's own.

## What existing tools do, and the opening

| Area | Observed pattern | Weakness we design against |
|---|---|---|
| Talent and creator CRMs ([search sample](https://beplan.io/agencies/), [CreatorsJet](https://creatorsjet.com/creator-campaigns)) | Roster, pipeline, deliverables, exclusivity calendar | Records terms; the search summaries sampled mention no explanation of why a deal stopped |
| Revenue intelligence ([Gong deal warnings](https://help.gong.io/docs/using-deal-warnings)) | Configurable warnings such as stalled in stage, ghosted, no activity; activity timeline; mitigation suggestions in a side panel | Built for sales pipelines. Many warnings describe symptoms (silence, time in stage) rather than the disagreement |
| Triage inboxes ([Linear Triage](https://linear.app/docs/triage)) | One queue, single-key accept, decline, snooze; declining asks for a reason | Good model to borrow: keyboard decisions with a recorded reason |

Domain: [usage rights](https://www.toptal.com/creator/post/usage-rights-for-creators) (how the brand may use content) and [exclusivity](https://www.toptal.com/creator/post/influencer-exclusivity-clause) (what else the creator may take) are separate, separately priced terms. So the interface shows them as separate lines, never as one "contract issue". W3 owns the domain research in `docs/w3/`.

## Evidence that shaped decisions

| Source | Finding | Design decision |
|---|---|---|
| [Amershi et al., CHI 2019](https://doi.org/10.1145/3290605.3300233) | 18 guidelines, including G2 (make clear how well the system can do it), G9 (efficient correction), G10 (scope services when in doubt), G11 (explain why), G14 (adapt cautiously), G15 (granular feedback), G16 (convey consequences of actions), G17 (global controls), G18 (notify about changes) | Confidence bands; edit and reject with reason; an abstain state; evidence behind every claim; a visible before and after; weights page |
| [Google PAIR, Explainability + Trust](https://pair.withgoogle.com/chapter/explainability-trust/) | Confidence can be shown as categories, alternatives, numbers or graphics; numbers can be hard to read; categories need a stated action | Words first (Strong, Moderate, Weak) with the heuristic value beside them, never a percentage; ranked alternatives always visible |
| [Buçinca, Malaya, Gajos, 2021](https://arxiv.org/abs/2102.09692) | Forcing people to engage reduced overreliance more than simple explanations, and was liked least | Add friction only at approval: show tier, consent need and the blocked alternative. No forced delays |
| [NN/g, explainable AI](https://www.nngroup.com/articles/explainable-ai/) | People rarely open citations; put sources beside the claim | Quote the source words inline instead of footnote numbers; a click highlights them in the record |
| [Gajos et al., CHI 2008](https://kgajos.seas.harvard.edu/papers/kgajos-chi08-predictability.pdf) | Accuracy and predictability both matter in adaptive interfaces, accuracy more | Navigation and layout frame never move; only the content of the canvas adapts |
| [WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/) | Adds focus not obscured, dragging alternatives, 24 by 24 px minimum targets (AA) | Targets at least 24 px, no drag-only control, no sticky element over focused content |

## What this adds up to

1. The unit of understanding is the **gap between two positions on a term**, not a deal score.
2. **Silence is a symptom.** Show it below the cause.
3. A recommendation is credible when the **rejected options and their reasons** sit beside it.
4. Adaptation has to be shown as **two separate things**: facts changed, or preferences changed.
5. "I don't know yet, ask this" is a first-class screen, not an error.

## Resources consulted

DevGrid's `canonical/` folder holds no UI guidance beyond skill routing; no code or screens were taken from it or from its repository cache. For the AI disclosure: the previews were authored with Claude using the `frontend-design` and `dataviz` skills. All layouts are original. Fonts are Schibsted Grotesk and Newsreader from Google Fonts.
