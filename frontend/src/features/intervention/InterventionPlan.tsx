/**
 * W19: the intervention plan, rendered from the existing decision.
 *
 * Presentational only: it reads the context it is given, calls no API, and
 * changes no decision. The top level answers "what now, and why"; evidence and
 * contingencies stay behind disclosure.
 */
import {
  CheckCircle2,
  ChevronDown,
  Compass,
  FileText,
  HelpCircle,
  Info,
  Link2,
  Lock,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react';
import { useId } from 'react';
import type { ConstraintCheck } from '../../api/contracts.gen';
import { EvidenceQuote } from '../../components/EvidenceQuote';
import { StatusTag, type Tone } from '../../components/StatusTag';
import { dayTime } from '../../lib/format';
import { actionLabel, approvalTierLabel, engineText, policyTitle } from '../../lib/labels';
import { deriveInterventionPlan, provenanceLabel } from './deriveInterventionPlan';
import type {
  ClarificationQuestion,
  InterventionPlanProps,
  PlanDependency,
  PlanMode,
} from './types';

const modeMeta: Record<PlanMode, { label: string; tone: Tone }> = {
  act: { label: 'Act now', tone: 'accent' },
  wait: { label: 'Wait', tone: 'info' },
  inquire: { label: 'Ask first', tone: 'warn' },
  stop: { label: 'Stop', tone: 'block' },
  blocked: { label: 'Blocked', tone: 'block' },
  reassess: { label: 'Reassess', tone: 'warn' },
};

const dependencyTone: Record<PlanDependency['status'], Tone> = {
  blocked: 'block',
  open: 'warn',
  in_progress: 'info',
  resolved: 'pass',
  unknown: 'unknown',
};

const basisLabel: Record<ClarificationQuestion['basis'], string> = {
  conflict: 'Unresolved conflict',
  unknown_claim: 'Unknown claim',
  unknown: 'Recorded unknown',
  dependency_owner: 'Missing owner',
  approval_level: 'Approval not stated',
  creator_consent: 'Consent not stated',
};

function CheckRow({ check, candidateLabel }: { check: ConstraintCheck; candidateLabel?: string }) {
  const block = check.severity === 'block';
  return (
    <li
      className={`rounded-lg border p-3 ${
        block ? 'border-block-border bg-block-bg/45' : 'border-warn-border bg-warn-bg/45'
      }`}
    >
      <p className="flex flex-wrap items-center gap-2">
        <StatusTag tone={block ? 'block' : 'warn'}>{block ? 'Blocks' : 'Warns'}</StatusTag>
        <span className="font-semibold text-ink">{policyTitle(check.policy_id)}</span>
        {candidateLabel && <span className="text-meta text-muted">on {candidateLabel}</span>}
      </p>
      <p className="mt-1.5 text-meta text-ink/90">{engineText(check.reason)}</p>
    </li>
  );
}

export function InterventionPlan({
  detail,
  decision,
  events,
  stale,
  provenance,
  className,
  engineTriggersShownElsewhere = false,
  policyChecksShownElsewhere = false,
}: InterventionPlanProps) {
  const base = useId();
  const id = (part: string) => `${base}-${part}`;
  const plan = deriveInterventionPlan({ detail, decision, events, stale, provenance });
  const lifecycle =
    plan.mode === 'stop' && (decision.status === 'approved' || decision.status === 'edited')
      ? { label: 'Settled', tone: 'plain' as Tone }
      : plan.mode === 'stop' && decision.status === 'rejected'
        ? { label: 'Rejected', tone: 'plain' as Tone }
        : null;
  const meta = lifecycle ?? modeMeta[plan.mode];
  const engineTriggers = new Set(
    (decision.explanation.what_would_change ?? []).map((trigger) => trigger.description),
  );
  const reassessWhen = engineTriggersShownElsewhere
    ? plan.reassessWhen.filter((trigger) => !engineTriggers.has(trigger.description))
    : plan.reassessWhen;
  const contingencies = engineTriggersShownElsewhere
    ? plan.contingencies.filter((contingency) => contingency.basis !== 'engine_trigger')
    : plan.contingencies;
  const triggersElsewhere = engineTriggersShownElsewhere && engineTriggers.size > 0;
  const eventList = [...events];
  const parties = {
    creatorName: detail.creator.name,
    brandName: detail.brand.name,
    contactName: detail.brand.contacts?.[0]?.name,
  };
  const consent = plan.guardrails.creatorConsentRequired;
  const consentText =
    consent === true ? 'required' : consent === false ? 'not required' : 'not stated';
  const consentTone: Tone = consent === true ? 'warn' : consent === false ? 'plain' : 'unknown';
  const checks = [...plan.guardrails.blockChecks, ...plan.guardrails.warnChecks];
  const evidenceCount = plan.evidenceGroups.reduce((total, group) => total + group.refs.length, 0);

  return (
    <section
      aria-labelledby={id('title')}
      className={`sheet p-5 sm:p-6 ${className ?? ''}`}
      data-plan-mode={plan.mode}
    >
      <header>
        <div className="flex flex-wrap items-center gap-2">
          <p className="eyebrow flex items-center gap-1.5">
            <FileText className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>Intervention plan</span>
          </p>
          <StatusTag tone={meta.tone}>{meta.label}</StatusTag>
          <StatusTag tone={provenance === 'live' ? 'pass' : 'info'}>
            {provenanceLabel[provenance]}
          </StatusTag>
          {plan.stale && <StatusTag tone="warn">Out of date</StatusTag>}
        </div>
        <h2 id={id('title')} className="mt-1.5">
          {plan.headline}
        </h2>
      </header>

      <div className="mt-4 rounded-lg border border-line bg-sunk/70 p-4">
        <p className="eyebrow">{plan.now.label}</p>
        <p className="mt-1 text-lead font-semibold text-ink">{plan.now.title}</p>
        <p className="mt-1.5 text-body text-ink/95">{plan.now.body}</p>
        {plan.now.expectedEffect && (
          <p className="mt-2 text-meta text-muted">
            <strong className="font-semibold text-ink">Expected effect:</strong>{' '}
            {plan.now.expectedEffect}
          </p>
        )}
      </div>

      <div className="mt-5">
        <h3 className="eyebrow">Why it matters</h3>
        <p className="mt-1.5 text-body text-ink">{plan.whyItMatters}</p>
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        <StatusTag>
          Approval level: {plan.guardrails.approvalTier ? approvalTierLabel(plan.guardrails.approvalTier) : 'not stated'}
        </StatusTag>
        <StatusTag tone={consentTone}>Creator consent: {consentText}</StatusTag>
        {plan.guardrails.policyVersion && (
          <StatusTag>Policies {plan.guardrails.policyVersion}</StatusTag>
        )}
      </div>

      <section aria-labelledby={id('waiting')} className="mt-6 border-t border-line pt-5">
        <h3 id={id('waiting')} className="eyebrow flex items-center gap-1.5">
          <Link2 className="size-3.5 text-accent-soft" aria-hidden="true" />
          <span>Who owes what</span>
        </h3>
        {plan.dependencies.length === 0 && plan.commitments.length === 0 ? (
          <p className="mt-2 text-meta text-muted">No unresolved dependency is recorded.</p>
        ) : (
          <>
            {plan.dependencies.length > 0 && (
              <ul className="m-0 mt-3 list-none space-y-2.5 p-0">
                {plan.dependencies.map((dependency) => (
                  <li
                    key={dependency.id}
                    className="rounded-lg border border-line bg-sunk/65 p-3.5"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusTag tone={dependencyTone[dependency.status]}>
                        {dependency.status === 'unknown'
                          ? 'Status unknown'
                          : dependency.status.replaceAll('_', ' ')}
                      </StatusTag>
                      <span className="font-semibold text-ink">{dependency.summary}</span>
                    </div>
                    <p className="mt-1 text-meta text-muted">
                      Owner:{' '}
                      <strong
                        className={
                          dependency.owner ? 'font-semibold text-ink' : 'font-semibold text-warn'
                        }
                      >
                        {dependency.ownerLabel}
                      </strong>
                      {' · '}
                      {dependency.dueAt ? `Due ${dayTime(dependency.dueAt)}` : 'No deadline recorded'}
                    </p>
                    {(dependency.evidenceVerified === false ||
                      dependency.evidenceVerified === null) && (
                      <div className="mt-2">
                        {dependency.evidenceVerified === false ? (
                          <StatusTag tone="warn">Evidence quote not verified</StatusTag>
                        ) : (
                          <StatusTag tone="unknown">No evidence attached</StatusTag>
                        )}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}

            {plan.commitments.length > 0 && (
              <div className="mt-4">
                <h4 className="eyebrow">Promised in the thread</h4>
                <ul className="m-0 mt-2 list-none space-y-2 p-0">
                  {plan.commitments.map((commitment) => (
                    <li key={commitment.id} className="flex flex-wrap items-center gap-2 text-body">
                      <StatusTag
                        tone={
                          commitment.status === 'missed'
                            ? 'block'
                            : commitment.status === 'open'
                              ? 'warn'
                              : 'plain'
                        }
                      >
                        {commitment.status}
                      </StatusTag>
                      <span className="text-ink">{commitment.description}</span>
                      <span className="text-meta text-muted">
                        ({commitment.partyLabel}
                        {commitment.dueAt
                          ? ` · due ${dayTime(commitment.dueAt)}`
                          : ' · no deadline recorded'}
                        )
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </section>

      <section aria-labelledby={id('know')} className="mt-6 border-t border-line pt-5">
        <h3 id={id('know')} className="eyebrow flex items-center gap-1.5">
          <HelpCircle className="size-3.5 text-accent-soft" aria-hidden="true" />
          <span>What we need to know</span>
        </h3>
        {plan.informationRequired.length === 0 ? (
          <p className="mt-2 text-meta text-muted">No open information request is recorded.</p>
        ) : (
          <ul className="m-0 mt-2.5 list-none space-y-2 p-0">
            {plan.informationRequired.map((item) => (
              <li
                key={item}
                className="rounded-lg border border-line bg-sunk/65 px-3.5 py-2.5 text-body text-ink"
              >
                {item}
              </li>
            ))}
          </ul>
        )}

        {plan.clarification && (
          <div className="mt-3 rounded-lg border border-accent-border/70 bg-accent-bg/25 p-3.5">
            <p className="eyebrow">Ask this first</p>
            <p className="mt-1 text-body font-semibold text-ink">{plan.clarification.question}</p>
            <p className="mt-1 text-meta text-muted">{plan.clarification.detail}</p>
            <div className="mt-2">
              <StatusTag tone="info">{basisLabel[plan.clarification.basis]}</StatusTag>
            </div>
          </div>
        )}
      </section>

      <div className="mt-6 grid gap-6 border-t border-line pt-5 sm:grid-cols-2">
        <section aria-labelledby={id('reassess')}>
          <h3 id={id('reassess')} className="eyebrow flex items-center gap-1.5">
            <Compass className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>Reassess when</span>
          </h3>
          {reassessWhen.length === 0 ? (
            <p className="mt-2 text-meta text-muted">No reassessment trigger is recorded.</p>
          ) : (
            <ul className="m-0 mt-2.5 list-none space-y-2 p-0">
              {reassessWhen.map((trigger) => (
                <li
                  key={trigger.description}
                  className="rounded-lg border border-line bg-sunk/60 p-3"
                >
                  <p className="font-semibold text-ink">{trigger.description}</p>
                  <p className="mt-1 text-meta text-muted">
                    <span className="font-medium text-ink">Watch for:</span> {trigger.if_observed}
                  </p>
                  <p className="mt-1 text-meta text-accent-bright">
                    <span className="font-medium">Then:</span> {trigger.effect}
                  </p>
                </li>
              ))}
            </ul>
          )}
          {triggersElsewhere && (
            <p className="mt-2 text-meta text-muted">
              The decision&rsquo;s own triggers are listed under &ldquo;What would change
              this&rdquo;.
            </p>
          )}
        </section>

        <section aria-labelledby={id('stop')}>
          <h3 id={id('stop')} className="eyebrow flex items-center gap-1.5">
            <Lock className="size-3.5 text-block" aria-hidden="true" />
            <span>Stop when</span>
          </h3>
          {plan.stopWhen.length === 0 ? (
            <p className="mt-2 text-meta text-muted">
              No stop condition applies while the decision is being reassessed.
            </p>
          ) : (
            <ul className="m-0 mt-2.5 list-disc space-y-1.5 pl-5 text-body text-ink">
              {plan.stopWhen.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <details className="group mt-6 rounded-lg border border-line bg-sunk/50 p-4">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-3">
          <span className="flex items-center gap-1.5 text-lead font-semibold text-ink">
            <TriangleAlert className="size-4 text-warn" aria-hidden="true" />
            <span>If the situation changes</span>
          </span>
          <ChevronDown
            className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </summary>
        <p className="mt-2 text-meta text-muted">
          Conditional planning statements, not new actions, approvals or terms.
        </p>
        {contingencies.length === 0 ? (
          <p className="mt-2 text-meta text-muted">
            No conditional outcome is recorded for this decision.
          </p>
        ) : (
          <ol className="m-0 mt-3 list-none space-y-2.5 p-0">
            {contingencies.map((contingency, index) => (
              <li
                key={`${contingency.condition}-${index}`}
                className="rounded-lg border border-line bg-surface/70 p-3"
              >
                <p className="text-meta font-semibold text-ink">
                  <span className="text-muted">If</span> {contingency.condition}
                </p>
                <p className="mt-1 text-meta text-accent-bright">
                  <span className="font-semibold">Then</span> {contingency.outcome}
                </p>
                <p className="mt-1 text-micro text-subtle">
                  {contingency.basis === 'engine_trigger'
                    ? 'From the decision’s own change triggers'
                    : contingency.basis === 'creator_consent'
                      ? 'Because creator consent is required'
                      : 'Because a dependency is still open'}
                </p>
              </li>
            ))}
          </ol>
        )}
      </details>

      {checks.length > 0 && policyChecksShownElsewhere && (
        <p className="mt-6 border-t border-line pt-5 text-meta text-muted">
          {checks.length} policy {checks.length === 1 ? 'check applies' : 'checks apply'} to this
          action; {checks.length === 1 ? 'it is' : 'they are'} listed with the action above.
        </p>
      )}

      {checks.length > 0 && !policyChecksShownElsewhere && (
        <section aria-labelledby={id('checks')} className="mt-6 border-t border-line pt-5">
          <h3 id={id('checks')} className="eyebrow flex items-center gap-1.5">
            <ShieldCheck className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>Policy checks on this plan</span>
          </h3>
          <ul className="m-0 mt-3 list-none space-y-2.5 p-0">
            {checks.map((check) => {
              const candidate = decision.candidates.find((c) => c.id === check.candidate_id);
              return (
                <CheckRow
                  key={`${check.candidate_id}-${check.policy_id}-${check.reason}`}
                  check={check}
                  candidateLabel={candidate ? actionLabel(candidate.type) : undefined}
                />
              );
            })}
          </ul>
          <p className="mt-2.5 text-micro text-subtle">
            Checks come from the decision, not from this screen. Not legal advice.
          </p>
        </section>
      )}

      <details className="group mt-6 rounded-lg border border-line bg-sunk/50 p-4">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-3">
          <span className="flex items-center gap-1.5 text-lead font-semibold text-ink">
            <CheckCircle2 className="size-4 text-pass" aria-hidden="true" />
            <span>Evidence behind this plan</span>
            <span className="text-meta font-normal text-muted tabular-nums">
              ({evidenceCount})
            </span>
          </span>
          <ChevronDown
            className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </summary>
        {plan.evidenceGroups.length === 0 ? (
          <p className="mt-3 text-meta text-muted">No evidence is attached to this decision.</p>
        ) : (
          plan.evidenceGroups.map((group) => (
            <div key={group.label} className="mt-4">
              <h4 className="eyebrow">{group.label}</h4>
              <div className="mt-2 space-y-2.5">
                {group.refs.map((reference) => (
                  <EvidenceQuote
                    key={`${reference.event_id}|${reference.quote}`}
                    dealId={detail.deal.id}
                    reference={reference}
                    events={eventList}
                    parties={parties}
                    fromDecision
                    showStance
                  />
                ))}
              </div>
            </div>
          ))
        )}
      </details>

      <div className="mt-4 flex items-start gap-2 border-t border-line pt-3 text-micro text-subtle">
        <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        <ul className="m-0 list-none space-y-1 p-0">
          {plan.limits.map((limit) => (
            <li key={limit}>{limit}</li>
          ))}
        </ul>
      </div>

      {plan.dependencies.some((d) => !d.dueAt) && (
        <p className="sr-only">
          A dependency without a recorded deadline is shown as unspecified, not as due now.
        </p>
      )}
      {plan.dependencies.some((d) => !d.owner) && (
        <p className="sr-only">
          A dependency without a recorded owner is shown as unassigned, not guessed.
        </p>
      )}
      <p className="sr-only">
        This plan reads the decision as of its creation time and does not run the engine.
      </p>
    </section>
  );
}
