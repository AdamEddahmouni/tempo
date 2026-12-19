/**
 * Statements in the shared W0 fixtures that the record does not support, marked beside
 * the text they concern. Nothing is rewritten: each caveat matches exact wording, so it
 * disappears once W0 corrects it, and tests/contracts.test.ts then fails.
 */
import type { Caveat } from '../api/source';

// One contradiction, repeated: the shared fixtures treat the brand as silent after its own message.
const brandWroteLast =
  'Not supported by the record: the brand wrote last, on Dec 15, and no reply from you is recorded.';

export const fixtureCaveats: Caveat[] = [
  'brand silent for 3 days',
  'Reply to the revised scope and the usage-rights counter',
  'the brand has not answered the revised scope',
  'The brand has not replied for three days',
  'A follow-up already went unanswered',
].map((match) => ({ match, note: brandWroteLast }));

/** Demo-only wording, used where the engine supplies no draft. */
export const illustrativeDrafts: Record<string, string> = {
  act_propose_terms:
    'Hi Jordan, to get this moving: two reels with 3 months organic plus 3 months paid media usage, a $500 usage fee ($4,700 total), and activewear exclusivity limited to 30 days. Would that work for your legal team?',
  act_counter_perpetual:
    'Hi Jordan, if usage has to stay perpetual, we would need $6,300, with activewear exclusivity capped at 30 days.',
  act_send_followup: 'Hi Jordan, any update on the revised scope?',
};

export const fixtureDataNotes: { title: string; detail: string }[] = [
  {
    title: 'The record shows the brand wrote last',
    detail:
      'Its Dec 15 message ends “Let me know if that works” and no reply from you is recorded. The sample data still says the deal is waiting on the brand.',
  },
  {
    title: 'Your $4,500 quote is not a tracked claim',
    detail:
      'The Dec 12 reply asks $4,500 all-in. The deal state records no claim for it, so the fee row compares the offer with the $4,000 floor only.',
  },
  {
    title: 'The brand reply, its decision and all draft messages are written for this demo',
    detail: 'No engine produced them. They are labelled illustrative where they appear.',
  },
];
