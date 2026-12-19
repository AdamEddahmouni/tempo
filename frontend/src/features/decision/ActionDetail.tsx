/** One option in full: commercial terms, visual 6-objective profile, reasoning, policy checks, and draft. */
import { ChevronDown, FileText, ShieldCheck } from 'lucide-react';
import type { ActionCandidate, ConstraintCheck, Decision, Event } from '../../api/contracts.gen';
import type { DecisionNotes } from '../../api/source';
import { CaveatNotes } from '../../components/Caveats';
import { EvidenceQuote, type Parties } from '../../components/EvidenceQuote';
import { StatusTag } from '../../components/StatusTag';
import { checksFor, isBlocked, recommendedAction } from '../../lib/decision';
import { sentenceCase } from '../../lib/format';
import { actionLabel, approvalTierLabel, engineText, factValue, objectiveLabel, policyTitle } from '../../lib/labels';

interface Props {
  decision: Decision;
  candidate: ActionCandidate;
  notes: DecisionNotes;
  events: Event[];
  parties: Parties;
}

const paramLabels: Record<string, [label: string, predicate: string]> = {
  term_description: ['Usage term', 'text'],
  base_fee_cents: ['Base fee', 'cents'],
  compensation_cents: ['Usage fee', 'cents'],
  usage_compensation_cents: ['Usage fee', 'cents'],
  organic_usage_cents: ['Organic usage fee', 'cents'],
  paid_media_cents: ['Paid-media fee', 'cents'],
  renewal_price_cents: ['Renewal price', 'cents'],
  target_budget_cents: ['Target budget', 'cents'],
  exclusivity_days: ['Exclusivity', 'days'],
  duration_days: ['Usage duration', 'days'],
  term_days: ['Usage duration', 'days'],
  usage_days: ['Usage duration', 'days'],
  payment_net_days: ['Payment terms', 'days'],
  payment_terms_days: ['Payment terms', 'days'],
  duration_minutes: ['Call length', 'minutes'],
  perpetual_usage: ['Perpetual usage', 'flag'],
  perpetual: ['Perpetual usage', 'flag'],
  paid_media: ['Paid media included', 'flag'],
  renewal_option: ['Renewal option', 'flag'],
  raw_footage: ['Raw footage included', 'flag'],
  account_level_access: ['Account-level access', 'flag'],
  commits_date: ['Commits schedule date', 'flag'],
  disclosure_required: ['Ad disclosure required', 'flag'],
  prefer_async_if_possible: ['Async preferred', 'flag'],
  do_not_send: ['Outbound hold', 'flag'],
  read_only: ['Read-only check', 'flag'],
  exclusivity_carveouts: ['Exclusivity carve-outs', 'list'],
  carveouts: ['Exclusivity carve-outs', 'list'],
  channels: ['Channels', 'list'],
  open_questions: ['Open questions', 'list'],
  exclusivity_conflict: ['Conflicting brand', 'text'],
  unbundled_line_items: ['Fee breakdown', 'breakdown'],
  pricing_basis: ['Pricing basis', 'code'],
  whitelisting_level: ['Whitelisting level', 'code'],
  max_revisions: ['Included revisions', 'count'],
  price_cents: ['Price', 'cents'],
  total_value_cents: ['Total', 'cents'],
  value_cents: ['Offer value', 'cents'],
  ask: ['Question', 'text'],
};

const HIDDEN_INTERNAL_PARAMS = new Set(['draft_message', 'execution']);

export function terms(candidate: ActionCandidate): [label: string, value: string][] {
  const params = candidate.params ?? {};
  const rows: [string, string][] = Object.entries(params)
    .filter(([key]) => !HIDDEN_INTERNAL_PARAMS.has(key))
    .map(([key, value]) => {
      // Engine params carry their unit in the key (base_fee_cents); show it in the value only.
      const [label, predicate] = paramLabels[key] ?? [
        sentenceCase(key.replace(/_(cents|days|minutes)$/, '')),
        key,
      ];
      const formatted =
        value == null
          ? factValue(predicate, value)
          : predicate === 'text'
            ? String(value)
            : factValue(predicate, value);
      return [label, formatted];
    });
  // A fee without a price leaves the amount the brand would pay open. Say so.
  if (
    'compensation_cents' in params &&
    !('base_fee_cents' in params) &&
    !('price_cents' in params) &&
    !('total_value_cents' in params)
  ) {
    rows.push(['Total', 'Not stated']);
  }
  return rows;
}

export const draftFor = (candidate: ActionCandidate, notes: DecisionNotes) => {
  const supplied = candidate.params?.draft_message;
  if (typeof supplied === 'string') {
    return { text: supplied, illustrative: notes.provenance !== 'live' };
  }
  const sample = notes.illustrativeDrafts[candidate.id];
  return sample ? { text: sample, illustrative: true } : null;
};

const checkTone = (check: ConstraintCheck) =>
  check.passed
    ? 'pass'
    : check.severity === 'block'
      ? 'block'
      : check.severity === 'warn'
        ? 'warn'
        : 'info';

const checkWord = (check: ConstraintCheck) =>
  check.passed
    ? 'Passes'
    : check.severity === 'block'
      ? 'Blocks'
      : check.severity === 'warn'
        ? 'Warns'
        : 'Note';

const barToneFor = (name: string, normalized: number) => {
  if (name === 'relationship_risk') {
    if (normalized >= 0.7) return 'meter-fill-pass';
    if (normalized >= 0.45) return 'meter-fill-warn';
    return 'meter-fill-block';
  }
  return '';
};

export function ActionDetail({ decision, candidate, notes, events, parties }: Props) {
  const checks = checksFor(decision, candidate.id);
  const score = (decision.ranking.ranked ?? []).find((s) => s.candidate_id === candidate.id);
  const draft = draftFor(candidate, notes);
  const whyNot = decision.explanation.rejected_actions?.find((r) => r.candidate_id === candidate.id);
  const tier = candidate.approval_tier;
  const consent = candidate.requires_creator_consent;
  const rows = terms(candidate);
  const recommended = recommendedAction(decision)?.id === candidate.id;
  const blocked = isBlocked(decision, candidate.id);
  const isPareto = (decision.ranking.pareto_candidate_ids ?? []).includes(candidate.id);
  const passCount = checks.filter((c) => c.passed).length;
  const warnCount = checks.filter((c) => !c.passed && c.severity === 'warn').length;
  const blockCount = checks.filter((c) => !c.passed && c.severity === 'block').length;

  return (
    <div className="space-y-6">
      {/* Option Hero Header */}
      <div className="border-b border-line pb-5">
        <div className="flex flex-wrap items-center gap-2">
          {blocked ? (
            <StatusTag tone="block">Blocked by policy</StatusTag>
          ) : recommended ? (
            <StatusTag tone="accent">Recommended action</StatusTag>
          ) : (
            <StatusTag>Alternative option</StatusTag>
          )}
          {isPareto && !blocked && (
            <span title="No other option is better on every priority">
              <StatusTag tone="info">Pareto-efficient</StatusTag>
            </span>
          )}
          {score && (
            <span className="ml-auto text-meta font-semibold text-accent-bright tabular-nums">
              Heuristic score {score.total.toFixed(3)}
            </span>
          )}
        </div>

        <h2 className="mt-2.5">{actionLabel(candidate.type)}</h2>
        <p className="mt-2 text-lead text-ink/95">{candidate.description}</p>

        <div className="mt-3 rounded-lg border border-line bg-sunk/70 px-3.5 py-2.5 text-meta">
          <span className="font-semibold text-muted">Expected effect: </span>
          <span className="text-ink">{candidate.expected_effect}</span>
        </div>

        <div className="mt-3 flex flex-wrap gap-2">
          {candidate.effort && <StatusTag>{sentenceCase(candidate.effort)} effort</StatusTag>}
          {tier && <StatusTag>Approval: {approvalTierLabel(tier)}</StatusTag>}
          {consent === true && <StatusTag tone="warn">Creator consent required</StatusTag>}
        </div>
      </div>

      {/* Commercial Terms Grid */}
      {rows.length > 0 && (
        <section aria-label="Terms proposed">
          <h3 className="eyebrow">Terms in this option</h3>
          <dl className="m-0 mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {rows.map(([label, value], index) => (
              <div
                key={`${label}:${index}`}
                className="rounded-lg border border-line bg-sunk/75 px-3.5 py-2.5"
              >
                <dt className="text-micro font-medium text-muted">{label}</dt>
                <dd className="m-0 mt-1 text-body font-semibold text-ink tabular-nums [overflow-wrap:anywhere]">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {/* Visual 6-Objective Heuristic Profile + Exact Weight Breakdown */}
      {score && !!score.components?.length && (
        <section aria-label="Objective profile">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="eyebrow">How this option scores</h3>
            <span className="text-micro text-subtle">
              Heuristic 0–1 ranking signals (not probabilities)
            </span>
          </div>

          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {score.components.map((c) => (
              <div
                key={c.name}
                className="rounded-lg border border-line bg-sunk/65 px-3.5 py-2.5"
              >
                <div className="flex items-baseline justify-between gap-2 text-meta">
                  <span className="font-medium text-ink">{objectiveLabel(c.name)}</span>
                  <span className="font-semibold text-ink tabular-nums">
                    {c.normalized.toFixed(2)}
                  </span>
                </div>
                <div className="meter mt-2" aria-hidden="true">
                  <div
                    className={`meter-fill ${barToneFor(c.name, c.normalized)}`}
                    style={{ width: `${Math.round(c.normalized * 100)}%` }}
                  />
                </div>
                <p className="mt-1.5 flex justify-between text-micro text-subtle tabular-nums">
                  <span>Weight {(c.weight * 100).toFixed(0)}%</span>
                  <span>+{c.contribution.toFixed(3)}</span>
                </p>
              </div>
            ))}
          </div>

          <details className="group mt-3">
            <summary className="link inline-flex cursor-pointer list-none items-center gap-1 text-meta">
              <ChevronDown
                className="size-3.5 transition-transform group-open:rotate-180"
                aria-hidden="true"
              />
              <span>How the ranking score adds up</span>
            </summary>
            <div className="mt-3 overflow-x-auto rounded-lg border border-line bg-sunk/60 p-3.5">
              <table className="table">
                <caption className="pb-2 text-left text-meta text-muted">
                  A ranking score orders the options. It is not the chance of success.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Objective</th>
                    <th scope="col">Value</th>
                    <th scope="col">Weight</th>
                    <th scope="col">Adds</th>
                  </tr>
                </thead>
                <tbody>
                  {score.components.map((c) => (
                    <tr key={c.name}>
                      <th scope="row" className="font-normal">
                        {objectiveLabel(c.name)}
                      </th>
                      <td className="tabular-nums">{c.normalized.toFixed(2)}</td>
                      <td className="tabular-nums">{c.weight.toFixed(2)}</td>
                      <td className="tabular-nums">{c.contribution.toFixed(3)}</td>
                    </tr>
                  ))}
                  <tr>
                    <th scope="row">Ranking score</th>
                    <td />
                    <td />
                    <td className="font-bold text-accent-bright tabular-nums">
                      {score.total.toFixed(3)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </details>
        </section>
      )}

      {/* Reasoning & Grounding Evidence */}
      <section aria-label="Reasoning" className="border-t border-line pt-5">
        <h3 className="eyebrow">Why</h3>
        {whyNot && (
          <p className="mt-2.5 rounded-lg border border-warn-border bg-warn-bg/55 px-3.5 py-2.5 text-meta text-ink">
            <strong className="font-semibold text-warn">Not chosen:</strong> {engineText(whyNot.reason)}
          </p>
        )}
        {candidate.rationale && (
          <>
            <p className="mt-2.5 text-body text-ink">{candidate.rationale}</p>
            <CaveatNotes text={candidate.rationale} />
          </>
        )}
        {!candidate.rationale && !whyNot && (
          <p className="mt-2 text-meta text-muted">No reason was supplied.</p>
        )}
        {!!candidate.evidence?.length && (
          <div className="mt-3.5 space-y-3">
            {candidate.evidence.map((ref) => (
              <EvidenceQuote
                key={`${ref.event_id}${ref.quote}`}
                reference={ref}
                events={events}
                parties={parties}
                dealId={decision.deal_id}
                fromDecision
                showStance
              />
            ))}
          </div>
        )}
      </section>

      {/* Policy & Safeguard Checks */}
      <section aria-label="Policy checks" className="border-t border-line pt-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="eyebrow flex items-center gap-1.5">
            <ShieldCheck className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>Policy checks</span>
          </h3>
          {checks.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-micro tabular-nums">
              {passCount > 0 && <span className="text-pass">{passCount} passed</span>}
              {warnCount > 0 && <span className="text-warn">{warnCount} warnings</span>}
              {blockCount > 0 && <span className="text-block">{blockCount} blocked</span>}
            </div>
          )}
        </div>

        {checks.length === 0 ? (
          <p className="mt-2 text-meta text-muted">No policy check is reported for this option.</p>
        ) : (
          <ul className="m-0 mt-3 list-none space-y-2.5 p-0">
            {checks.map((check) => (
              <li
                key={`${check.policy_id}${check.reason}`}
                className={`rounded-lg border p-3 ${
                  !check.passed && check.severity === 'block'
                    ? 'border-block-border bg-block-bg/45'
                    : !check.passed && check.severity === 'warn'
                      ? 'border-warn-border bg-warn-bg/45'
                      : 'border-line bg-sunk/60'
                }`}
              >
                <p className="flex flex-wrap items-center gap-2">
                  <StatusTag tone={checkTone(check)}>{checkWord(check)}</StatusTag>
                  <span className="font-semibold text-ink">{policyTitle(check.policy_id)}</span>
                </p>
                <p className="mt-1.5 text-meta text-ink/90">{engineText(check.reason)}</p>
                <CaveatNotes text={check.reason} />
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2.5 text-micro text-subtle">
          Checks come from the decision, not from this screen. Not legal advice.
        </p>
      </section>

      {/* Draft Message Preview */}
      {draft && (
        <section aria-label="Draft message" className="border-t border-line pt-5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="eyebrow flex items-center gap-1.5">
              <FileText className="size-3.5 text-accent-soft" aria-hidden="true" />
              <span>Draft message</span>
            </h3>
            {draft.illustrative && <StatusTag tone="info">Illustrative</StatusTag>}
          </div>
          <p className="mt-2.5 rounded-lg border border-dashed border-line-strong bg-sunk p-4 text-body whitespace-pre-line text-ink">
            {draft.text}
          </p>
          <p className="mt-1.5 text-micro text-subtle">
            A draft only. Nothing is sent from this product.
          </p>
        </section>
      )}
    </div>
  );
}
