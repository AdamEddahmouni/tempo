# OVO Hack 48 — Spotlight Requirements & 30-Point Execution Plan

> **Purpose:** Reference for Adam and W10 to complete OVO Hack 48 Spotlight deliverables (`30 / 100` overall competition weight) honestly, without referrals or fabricated activity, while respecting the pre-close vs. post-close window split.
> **Verified Against:** `https://crm.ovotalent.com/api/public/hack48`, `portal.js`, and `timeline.js`.

---

## 1. Critical Posting-Window Split (`America/New_York` / EST)

| Window | Cutoff (EST) | Eligible Activities |
|---|---|---|
| **Pre-Build-Close Window** | **Before Sun 2026-12-20 07:00 EST** | `story` (`×1`, +3), `update` (`×3`, +6), `vlog` (`×2`, +10, 30–90s public video), and `help` (`×3`, +3 in official Discord) **must be posted before `07:00 EST`**. |
| **Post-Build Window** | **Sun 2026-12-20 07:00 – 13:00 EST** | **Only** `demo` (`×1`, +5 public 2–3 min YouTube/Vimeo demo) and `post` (`×2`, +4 public X / LinkedIn project posts) may be posted after `07:00 EST`. |
| **Final Proof Lock** | **Sun 2026-12-20 13:00 EST** | Hard cutoff to submit all Spotlight proof links/screenshots at `https://crm.ovotalent.com/hackathon/#spotlight`. |

---

## 2. Spotlight Activity Summary (`30`-Point Cap)

| Key | Activity | Pts | Max | Max Pts | Platform & Rules |
|---|---|---:|---:|---:|---|
| `story` | "I'm in" Story | `3` | `1` | `3` | Public Instagram Story tagging OVO + `#OVOHack48`; screenshot before 24h expiry. |
| `update` | Build Update Story | `2` | `3` | `6` | Three distinct build-progress Instagram Stories tagging OVO + `#OVOHack48`. |
| `vlog` | Build Vlog | `5` | `2` | `10` | Two **30–90s** public build videos (Instagram Reels / YouTube Shorts) posted before `07:00 EST`. |
| `help` | Help a Participant | `1` | `3` | `3` | Helpful technical/competition answers in official OVO Discord (message link + screenshot). |
| `demo` | Public Demo Video | `5` | `1` | `5` | Same **2–3 min Public YouTube** demo video submitted on Devpost & OVO Portal (`auto-verified` on YouTube). |
| `post` | Project Post | `2` | `2` | `4` | Two distinct public posts (**1 on X** `auto-verified` + **1 on LinkedIn Public**) sharing Tempo, repo, and demo video. |

**Total Without Referrals:** `3 + 6 + 10 + 3 + 5 + 4 = 31` eligible points -> **capped at `30 / 30`**.

---

## 3. Operational Guardrails

1. **Zero secret exposure:** Mask environment variables (`ADAPTION_API_KEY`), private bookmarks/emails, and never display `%USERPROFILE%\.w4_heldout` in any screenshot, story, or video.
2. **Honest technical claims:** Present Tempo's simulated-action safety (`real_outbound_actions: false`), deterministic `rules_only` execution, and exact-quote verification accurately—never claim autonomous external email sending or official OVO Arena scores.
3. **Never commit personal screenshots into the code repository:** Host Spotlight proof screenshots externally (e.g., public-viewable Drive/image link) so the git repository stays clean.
