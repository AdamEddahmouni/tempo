/**
 * The one place a manager acts. Docked cleanly in-flow (never overlapping content).
 * Blocked options offer zero action controls. A, E and R work only while this dock has focus.
 * Nothing is ever sent externally.
 */
import {
  AlertTriangle,
  Check,
  Lock,
  Pencil,
  RefreshCw,
  ShieldAlert,
  ThumbsDown,
} from 'lucide-react';
import { useId, useState, type FormEvent, type KeyboardEvent } from 'react';
import type {
  ActionCandidate,
  Decision,
  DecisionStatus,
  FeedbackReason,
  FeedbackRequest,
  PreferenceScope,
} from '../../api/contracts.gen';
import { SourceError, type DecisionNotes } from '../../api/source';
import { useDesk } from '../../app/store';
import { Dialog } from '../../components/Dialog';
import { type Parties } from '../../components/EvidenceQuote';
import { StatusTag } from '../../components/StatusTag';
import { isBlocked, recommendedAction } from '../../lib/decision';
import { actionLabel, approvalTierLabel, engineText, objectiveLabel, policyTitle, reasonLabels } from '../../lib/labels';
import { objectiveKeys, type ObjectiveKey } from '../../lib/ranking';
import { draftFor } from './ActionDetail';

type Mode = 'approve' | 'edit' | 'choose' | 'reject';

export interface ScopeTargets {
  dealId: string;
  creatorId?: string;
  brandId?: string;
}

interface Props {
  decision: Decision;
  candidate: ActionCandidate;
  notes: DecisionNotes;
  parties: Parties;
  stale: boolean;
  refreshing?: boolean;
  latestDecisionId?: string | null;
  scopeTargets?: ScopeTargets;
}

const WEIGHT_MOVING_REASONS = new Set<FeedbackReason>([
  'preference_changed',
  'too_passive',
  'too_aggressive',
]);

const EDITABLE_COMMERCIAL_TYPES = new Set([
  'propose_usage_terms',
  'counter_offer',
  'prepare_redline',
  'accept_terms',
]);

const terminalMeta: Record<
  Exclude<DecisionStatus, 'proposed'>,
  { tag: string; tone: 'pass' | 'warn' | 'info'; detail: string }
> = {
  approved: {
    tag: 'Approved (simulated)',
    tone: 'pass',
    detail:
      'This recommendation is already approved. The approval is simulated, so nothing was sent.',
  },
  edited: {
    tag: 'Edited proposal recorded',
    tone: 'pass',
    detail:
      'This recommendation is already settled with your edit. The edit passed every hard policy check and was recorded as a simulation, so nothing was sent.',
  },
  rejected: {
    tag: 'Rejected',
    tone: 'warn',
    detail: 'This recommendation is already rejected. Nothing was sent.',
  },
  superseded: {
    tag: 'Superseded',
    tone: 'info',
    detail:
      'A newer recommendation replaced this one. Nothing was sent.',
  },
};

export function ApprovalBar({
  decision,
  candidate,
  notes,
  parties,
  stale,
  refreshing = false,
  latestDecisionId,
  scopeTargets,
}: Props) {
  const { source, pin, refresh, announce } = useDesk();
  const [mode, setMode] = useState<Mode | null>(null);
  const [rerunning, setRerunning] = useState(false);
  const [rerunError, setRerunError] = useState<string>();
  const recommended = recommendedAction(decision)?.id === candidate.id;
  const blocked = isBlocked(decision, candidate.id);
  const status: DecisionStatus = decision.status ?? 'proposed';
  const decided = status !== 'proposed';
  const inactive = stale || refreshing;
  const closed = inactive || decided;
  const hasNewerDecision = !!latestDecisionId && latestDecisionId !== decision.id;

  const keys: Record<string, Mode | undefined> = recommended
    ? { a: 'approve', e: 'edit', r: 'reject' }
    : { e: 'choose', r: 'reject' };

  const onKeyDown = (event: KeyboardEvent) => {
    if (closed || blocked || mode || event.altKey || event.ctrlKey || event.metaKey) return;
    const target = event.target as HTMLElement | null;
    if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
    const next = keys[event.key.toLowerCase()];
    if (next) {
      event.preventDefault();
      setMode(next);
    }
  };

  const runFreshDecision = async () => {
    setRerunning(true);
    setRerunError(undefined);
    try {
      const next = await source.runDecision(decision.deal_id);
      pin(decision.deal_id, next.id);
      refresh();
      announce('Generated a new recommendation.');
    } catch (cause) {
      setRerunError(cause instanceof Error ? cause.message : 'Could not run a new recommendation.');
    } finally {
      setRerunning(false);
    }
  };

  let body;
  let frameClass = 'sheet-elevated border-accent-border/80';

  if (blocked) {
    frameClass =
      'rounded-xl border border-block-border border-l-4 border-l-block-solid bg-block-bg/55';
    body = (
      <p className="flex items-start gap-2.5 text-body text-block">
        <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span>
          This option fails a hard policy. You can read it, but it cannot be approved or chosen.
        </span>
      </p>
    );
  } else if (decided) {
    const meta = terminalMeta[status];
    frameClass =
      meta.tone === 'pass'
        ? 'rounded-xl border border-pass-border border-l-4 border-l-pass-solid bg-pass-bg/45'
        : meta.tone === 'warn'
          ? 'rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/50'
          : 'rounded-xl border border-info-border border-l-4 border-l-accent-soft bg-info-bg/55';
    body = (
      <div className="space-y-3">
        <p className="flex flex-wrap items-center gap-2.5">
          <StatusTag tone={meta.tone}>{meta.tag}</StatusTag>
          <span className="text-meta text-ink">{meta.detail}</span>
        </p>
        {status === 'superseded' && hasNewerDecision && (
          <div>
            <button
              type="button"
              className="btn btn-primary btn-small"
              onClick={() => {
                pin(decision.deal_id, latestDecisionId);
                announce('Showing the latest recommendation.');
              }}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              <span>View latest recommendation</span>
            </button>
          </div>
        )}
        {status === 'rejected' && !hasNewerDecision && source.kind === 'http' && (
          <div>
            <button
              type="button"
              className="btn btn-primary btn-small"
              disabled={rerunning}
              onClick={runFreshDecision}
            >
              <RefreshCw
                className={`size-3.5 ${rerunning ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              <span>{rerunning ? 'Running…' : 'Run the recommendation again'}</span>
            </button>
          </div>
        )}
        {rerunError && (
          <p role="alert" className="text-meta text-block">
            {rerunError}
          </p>
        )}
      </div>
    );
  } else {
    body = (
      <>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            {recommended ? (
              <>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={inactive}
                  onClick={() => setMode('approve')}
                >
                  <Check className="size-4" aria-hidden="true" />
                  <span>Approve</span>
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={inactive}
                  onClick={() => setMode('edit')}
                >
                  <Pencil className="size-4" aria-hidden="true" />
                  <span>Edit proposal</span>
                </button>
              </>
            ) : (
              <button
                type="button"
                className="btn btn-primary"
                disabled={inactive}
                onClick={() => setMode('choose')}
              >
                <Check className="size-4" aria-hidden="true" />
                <span>Propose this instead</span>
              </button>
            )}
            <button
              type="button"
              className="btn btn-quiet"
              disabled={inactive}
              onClick={() => setMode('reject')}
            >
              <ThumbsDown className="size-4" aria-hidden="true" />
              <span>Reject</span>
            </button>
          </div>
          <span className="text-micro font-medium text-subtle uppercase tracking-[0.06em]">
            Simulated · No external send
          </span>
        </div>
        <p className="mt-2.5 text-meta text-muted">
          {stale
            ? 'Off because newer information or policy changes arrived. Review the update first.'
            : recommended
              ? 'Simulated: nothing is sent. Tempo checks edited proposals against every hard policy. Shortcuts when focused: A approves, E edits, R rejects.'
              : 'Simulated: nothing is sent. Tempo checks alternative proposals against every hard policy. Shortcuts when focused: E proposes, R rejects.'}
        </p>
      </>
    );
  }

  return (
    <div
      role="group"
      aria-label="Your decision"
      tabIndex={-1}
      onKeyDown={onKeyDown}
      className={`${frameClass} p-4 sm:p-5`}
    >
      {body}
      {mode && (
        <FeedbackDialog
          mode={mode}
          decision={decision}
          candidate={candidate}
          notes={notes}
          parties={parties}
          scopeTargets={scopeTargets ?? { dealId: decision.deal_id }}
          onClose={() => setMode(null)}
        />
      )}
    </div>
  );
}

const titles: Record<Mode, string> = {
  approve: 'Approve this option',
  edit: 'Propose an edited action',
  choose: 'Propose this option instead',
  reject: 'Reject this option',
};

const confirmLabels: Record<Mode, string> = {
  approve: 'Approve without sending',
  edit: 'Submit proposal for validation',
  choose: 'Submit proposal for validation',
  reject: 'Record the rejection',
};

const defaultReason: Record<Mode, FeedbackReason | ''> = {
  approve: 'other',
  edit: 'other',
  choose: 'wrong_action',
  reject: '',
};

interface DialogProps {
  mode: Mode;
  decision: Decision;
  candidate: ActionCandidate;
  notes: DecisionNotes;
  parties: Parties;
  scopeTargets: ScopeTargets;
  onClose(): void;
}

interface PolicyViolationItem {
  policy_id: string;
  reason: string;
  severity?: string;
}

interface StructuredErrorState {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

function readCentsAsUsd(params: Record<string, unknown> | undefined, keys: string[]): string {
  if (!params) return '';
  for (const key of keys) {
    const val = params[key];
    if (typeof val === 'number' && Number.isFinite(val)) return String(val / 100);
  }
  return '';
}

function readIntParam(params: Record<string, unknown> | undefined, key: string): string {
  const val = params?.[key];
  return typeof val === 'number' && Number.isFinite(val) ? String(val) : '';
}

function FeedbackDialog({
  mode,
  decision,
  candidate,
  notes,
  parties,
  scopeTargets,
  onClose,
}: DialogProps) {
  const { source, recordFeedback, pin, refresh, announce } = useDesk();
  const draft = draftFor(candidate, notes);
  const initialParams = (candidate.params ?? {}) as Record<string, unknown>;

  const [reason, setReason] = useState<FeedbackReason | ''>(defaultReason[mode]);
  const [note, setNote] = useState('');
  const [text, setText] = useState(draft?.text ?? '');
  const [feeUsd, setFeeUsd] = useState(() =>
    readCentsAsUsd(initialParams, ['base_fee_cents', 'price_cents', 'value_cents', 'total_value_cents']),
  );
  const [usageFeeUsd, setUsageFeeUsd] = useState(() =>
    readCentsAsUsd(initialParams, ['usage_compensation_cents', 'compensation_cents', 'paid_media_cents']),
  );
  const [exclusivityDays, setExclusivityDays] = useState(() =>
    readIntParam(initialParams, 'exclusivity_days'),
  );
  const [perpetualRights, setPerpetualRights] = useState(() => Boolean(initialParams.perpetual));

  const [preferKey, setPreferKey] = useState<ObjectiveKey>('revenue_impact');
  const [overKey, setOverKey] = useState<ObjectiveKey>('time_to_effect');
  const [stepSize, setStepSize] = useState<number>(0.03);
  const [scope, setScope] = useState<PreferenceScope>('deal');

  const [consented, setConsented] = useState(false);
  const [serverRequiresConsent, setServerRequiresConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<StructuredErrorState>();

  const reasonId = useId();
  const noteId = useId();
  const textId = useId();
  const feeId = useId();
  const usageFeeId = useId();
  const exclusivityId = useId();
  const preferId = useId();
  const overId = useId();
  const stepId = useId();
  const scopeIdAttr = useId();

  const consent = candidate.requires_creator_consent;
  const tier = candidate.approval_tier;
  const sends = mode === 'approve' || mode === 'choose' || mode === 'edit';
  const isProposal = mode === 'edit' || mode === 'choose';
  const canAdjustTerms =
    mode === 'edit' &&
    (EDITABLE_COMMERCIAL_TYPES.has(candidate.type) ||
      feeUsd !== '' ||
      usageFeeUsd !== '' ||
      exclusivityDays !== '');
  const proposedAddsConsentTrigger =
    mode === 'edit' &&
    ((exclusivityDays.trim() !== '' && Number(exclusivityDays) > 0) || perpetualRights);
  const needsAcknowledgement =
    sends && (consent === true || serverRequiresConsent || proposedAddsConsentTrigger);
  const alternative = recommendedAction(decision)?.id !== candidate.id;
  const adjustsWeights = Boolean(reason && WEIGHT_MOVING_REASONS.has(reason));

  const handlePreferChange = (nextPrefer: ObjectiveKey) => {
    setPreferKey(nextPrefer);
    if (nextPrefer === overKey) {
      const fallback = objectiveKeys.find((k) => k !== nextPrefer) ?? 'time_to_effect';
      setOverKey(fallback);
    }
  };

  const resolveScopeId = (selectedScope: PreferenceScope): string | null => {
    if (selectedScope === 'deal') return scopeTargets.dealId;
    if (selectedScope === 'creator') return scopeTargets.creatorId ?? null;
    if (selectedScope === 'brand') return scopeTargets.brandId ?? null;
    return null;
  };

  const buildEditedCandidate = (): ActionCandidate | null => {
    if (mode === 'choose') return candidate;
    if (mode !== 'edit') return null;

    const nextParams: Record<
      string,
      ActionCandidate['params'] extends Record<string, infer V> ? V : unknown
    > = {
      ...(candidate.params ?? {}),
    };
    if (draft !== null || text.trim().length > 0) {
      nextParams.draft_message = text;
    }
    if (canAdjustTerms) {
      if (feeUsd.trim() !== '' && Number.isFinite(Number(feeUsd))) {
        const cents = Math.round(Number(feeUsd) * 100);
        const existingFeeKey = (
          ['base_fee_cents', 'price_cents', 'value_cents', 'total_value_cents'] as const
        ).find((k) => k in initialParams);
        nextParams[existingFeeKey ?? 'base_fee_cents'] = cents;
      }
      if (usageFeeUsd.trim() !== '' && Number.isFinite(Number(usageFeeUsd))) {
        const cents = Math.round(Number(usageFeeUsd) * 100);
        const existingUsageKey = (
          ['usage_compensation_cents', 'compensation_cents', 'paid_media_cents'] as const
        ).find((k) => k in initialParams);
        nextParams[existingUsageKey ?? 'compensation_cents'] = cents;
      }
      if (exclusivityDays.trim() !== '' && Number.isFinite(Number(exclusivityDays))) {
        nextParams.exclusivity_days = Math.round(Number(exclusivityDays));
      }
      if (perpetualRights || 'perpetual' in initialParams) {
        nextParams.perpetual = perpetualRights;
      }
    }
    return {
      ...candidate,
      params: nextParams as ActionCandidate['params'],
    };
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!reason) {
      setError({ code: 'validation', message: 'Pick a reason first.' });
      return;
    }
    // Fixture source has no server-side W5 consent gate; enforce locally there while letting Live API validate authoritatively.
    if (source.kind === 'fixtures' && needsAcknowledgement && !consented) {
      setError({
        code: 'creator_consent_required',
        message: `Confirm that ${parties.creatorName} must agree before you record this simulated decision.`,
      });
      return;
    }

    const edited = buildEditedCandidate();
    const request: FeedbackRequest = {
      verdict: mode === 'approve' ? 'approve' : mode === 'reject' ? 'reject' : 'edit',
      reason_code: reason,
      note: note.trim() || null,
      edited_action: edited,
      ...(sends ? { creator_consent_confirmed: consented } : {}),
      ...(adjustsWeights
        ? {
            scope,
            scope_id: resolveScopeId(scope),
          }
        : {}),
      ...(reason === 'preference_changed'
        ? {
            preference_direction: {
              prefer: preferKey,
              over: overKey,
              step: stepSize,
            },
          }
        : {}),
    };

    setBusy(true);
    setError(undefined);
    try {
      const before = (
        await source.getPreferences({
          dealId: scopeTargets.dealId,
          creatorId: scopeTargets.creatorId,
          brandId: scopeTargets.brandId,
        })
      ).snapshot;
      const response = await source.submitFeedback(decision.id, request, candidate.id);
      recordFeedback({
        dealId: decision.deal_id,
        candidateId: candidate.id,
        previous: decision,
        before,
        response,
      });
      announce('Recorded. Nothing was sent.');
      onClose();
    } catch (cause) {
      if (cause instanceof SourceError) {
        if (cause.code === 'creator_consent_required') {
          setServerRequiresConsent(true);
        }
        setError({
          code: cause.code,
          message: cause.message,
          details: cause.details,
        });
      } else {
        setError({
          code: 'unknown',
          message: cause instanceof Error ? cause.message : 'That could not be recorded.',
        });
      }
      setBusy(false);
    }
  };

  const recoverFromStale = async () => {
    setBusy(true);
    try {
      const latestId =
        typeof error?.details?.latest_decision_id === 'string'
          ? error.details.latest_decision_id
          : undefined;
      if (latestId && latestId !== decision.id) {
        pin(decision.deal_id, latestId);
      } else {
        const fresh = await source.runDecision(decision.deal_id);
        pin(decision.deal_id, fresh.id);
      }
      refresh();
      announce('Loaded the updated recommendation.');
      onClose();
    } catch (cause) {
      setError({
        code: 'recovery_failed',
        message: cause instanceof Error ? cause.message : 'Could not refresh the recommendation.',
      });
      setBusy(false);
    }
  };

  const recoverFromFinalized = () => {
    refresh();
    announce('Refreshed the finalized decision state.');
    onClose();
  };

  return (
    <Dialog title={titles[mode]} onClose={onClose}>
      <form onSubmit={submit} className="mt-4 space-y-4">
        <p className="text-body text-ink">
          <strong className="font-semibold text-white">{actionLabel(candidate.type)}.</strong>{' '}
          {candidate.description}
        </p>

        <p className="rounded-lg border border-info-border/75 bg-info-bg/55 p-3.5 text-meta text-ink">
          {isProposal ? (
            <>
              <strong className="font-semibold text-accent-bright">
                Tempo will check this proposal first.
              </strong>{' '}
              Your proposed action is checked against every active hard policy and the creator
              consent rules before it is recorded as a simulated decision. No message goes to{' '}
              {parties.brandName} or anyone else.
            </>
          ) : (
            <>
              This records your choice. No message goes to {parties.brandName} or anyone else.
            </>
          )}
        </p>

        {sends && (
          <p className="text-meta text-muted">
            {tier
              ? `Approval level: ${approvalTierLabel(tier)}.`
              : 'The decision states no approval level.'}{' '}
            {consent === undefined && `It does not say whether ${parties.creatorName} has to agree.`}
          </p>
        )}

        {mode === 'edit' && (
          <div className="space-y-3">
            <div>
              <label htmlFor={textId} className="mb-1.5 block text-meta font-semibold text-ink">
                Proposed draft message
              </label>
              <textarea
                id={textId}
                className="field"
                rows={4}
                required={draft !== null}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
            </div>

            {canAdjustTerms && (
              <details className="rounded-xl border border-line bg-sunk/80 p-3.5" open>
                <summary className="cursor-pointer text-meta font-semibold text-accent-bright">
                  Adjust proposed commercial terms (validated by server)
                </summary>
                <p className="mt-1.5 text-meta text-muted">
                  Any modified commercial terms are re-validated by the server against hard policy
                  floors, exclusivity caps, and usage-rights compensation rules.
                </p>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  <div>
                    <label htmlFor={feeId} className="mb-1 block text-meta font-medium text-ink">
                      Proposed fee (USD)
                    </label>
                    <input
                      id={feeId}
                      type="number"
                      min={0}
                      step="1"
                      className="field"
                      placeholder="e.g. 4200"
                      value={feeUsd}
                      onChange={(e) => setFeeUsd(e.target.value)}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor={usageFeeId}
                      className="mb-1 block text-meta font-medium text-ink"
                    >
                      Usage fee (USD)
                    </label>
                    <input
                      id={usageFeeId}
                      type="number"
                      min={0}
                      step="1"
                      className="field"
                      placeholder="e.g. 1200"
                      value={usageFeeUsd}
                      onChange={(e) => setUsageFeeUsd(e.target.value)}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor={exclusivityId}
                      className="mb-1 block text-meta font-medium text-ink"
                    >
                      Exclusivity (days)
                    </label>
                    <input
                      id={exclusivityId}
                      type="number"
                      min={0}
                      step="1"
                      className="field"
                      placeholder="e.g. 30"
                      value={exclusivityDays}
                      onChange={(e) => setExclusivityDays(e.target.value)}
                    />
                  </div>
                </div>
                <label className="mt-3 flex min-h-9 cursor-pointer items-center gap-2 text-meta text-ink">
                  <input
                    type="checkbox"
                    className="size-4 accent-[var(--color-accent)]"
                    checked={perpetualRights}
                    onChange={(e) => setPerpetualRights(e.target.checked)}
                  />
                  <span>Grant perpetual paid-media usage rights in proposal</span>
                </label>
              </details>
            )}
          </div>
        )}

        {mode !== 'approve' && (
          <>
            <div>
              <label htmlFor={reasonId} className="mb-1.5 block text-meta font-semibold text-ink">
                Reason
              </label>
              <select
                id={reasonId}
                className="field"
                required
                value={reason}
                onChange={(e) => setReason(e.target.value as FeedbackReason)}
              >
                <option value="" disabled>
                  Choose a reason
                </option>
                {Object.entries(reasonLabels).map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            {reason === 'preference_changed' && (
              <fieldset className="m-0 space-y-3 rounded-xl border border-accent-border/70 bg-sunk/80 p-3.5">
                <legend className="px-1 text-meta font-semibold text-accent-bright">
                  Preference direction
                </legend>
                <p className="text-meta text-muted">
                  Choose which objective should weigh higher and which objective it trades off
                  against. Hard policies remain enforced regardless of weights.
                </p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor={preferId}
                      className="mb-1 block text-meta font-medium text-ink"
                    >
                      Prioritize objective
                    </label>
                    <select
                      id={preferId}
                      className="field"
                      value={preferKey}
                      onChange={(e) => handlePreferChange(e.target.value as ObjectiveKey)}
                    >
                      {objectiveKeys.map((key) => (
                        <option key={key} value={key}>
                          {objectiveLabel(key)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor={overId} className="mb-1 block text-meta font-medium text-ink">
                      Trade off against
                    </label>
                    <select
                      id={overId}
                      className="field"
                      value={overKey}
                      onChange={(e) => setOverKey(e.target.value as ObjectiveKey)}
                    >
                      {objectiveKeys
                        .filter((key) => key !== preferKey)
                        .map((key) => (
                          <option key={key} value={key}>
                            {objectiveLabel(key)}
                          </option>
                        ))}
                    </select>
                  </div>
                </div>
                <div>
                  <label htmlFor={stepId} className="mb-1 block text-meta font-medium text-ink">
                    Adjustment step
                  </label>
                  <select
                    id={stepId}
                    className="field"
                    value={String(stepSize)}
                    onChange={(e) => setStepSize(Number(e.target.value))}
                  >
                    <option value="0.015">Gentle (±0.015)</option>
                    <option value="0.03">Standard (±0.03)</option>
                    <option value="0.05">Strong (±0.05 max)</option>
                  </select>
                </div>
              </fieldset>
            )}

            {adjustsWeights && (
              <div>
                <label
                  htmlFor={scopeIdAttr}
                  className="mb-1.5 block text-meta font-semibold text-ink"
                >
                  Preference scope
                </label>
                <select
                  id={scopeIdAttr}
                  className="field"
                  value={scope}
                  onChange={(e) => setScope(e.target.value as PreferenceScope)}
                >
                  <option value="deal">
                    This deal only ({parties.creatorName} × {parties.brandName})
                  </option>
                  {scopeTargets.creatorId && (
                    <option value="creator">All deals for {parties.creatorName} (creator)</option>
                  )}
                  {scopeTargets.brandId && (
                    <option value="brand">All deals with {parties.brandName} (brand)</option>
                  )}
                  <option value="manager">Manager default (all deals)</option>
                </select>
                <p className="mt-1.5 text-meta text-muted">
                  Scoped updates keep preference learning bounded so one deal does not silently
                  alter unrelated creators.
                </p>
              </div>
            )}

            <div>
              <label htmlFor={noteId} className="mb-1.5 block text-meta font-semibold text-ink">
                Note <span className="font-normal text-muted">(optional)</span>
              </label>
              <textarea
                id={noteId}
                className="field"
                rows={2}
                maxLength={4000}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
            </div>
          </>
        )}

        {mode === 'reject' && alternative && source.kind === 'http' && (
          <p className="text-meta text-muted">
            The API records rejection against the decision as a whole and re-evaluates ranking
            weights if applicable.
          </p>
        )}

        {needsAcknowledgement && (
          <label
            className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3.5 text-meta transition-colors ${
              error?.code === 'creator_consent_required'
                ? 'border-block-solid bg-block-bg/55 text-ink'
                : 'border-warn-border bg-warn-bg/45 text-ink'
            }`}
          >
            <input
              type="checkbox"
              className="mt-0.5 size-4 shrink-0 accent-[var(--color-accent)]"
              checked={consented}
              onChange={(e) => setConsented(e.target.checked)}
            />
            <span>
              {parties.creatorName} has to agree before anything is sent, and I confirm creator
              consent is acknowledged.
            </span>
          </label>
        )}

        {error && (
          <FeedbackErrorAlert
            error={error}
            parties={parties}
            busy={busy}
            onRecoverStale={recoverFromStale}
            onRecoverFinalized={recoverFromFinalized}
          />
        )}

        <div className="flex flex-wrap justify-end gap-2.5 border-t border-line pt-4">
          <button type="button" className="btn btn-quiet" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? 'Submitting…' : confirmLabels[mode]}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function FeedbackErrorAlert({
  error,
  parties,
  busy,
  onRecoverStale,
  onRecoverFinalized,
}: {
  error: StructuredErrorState;
  parties: Parties;
  busy: boolean;
  onRecoverStale(): void;
  onRecoverFinalized(): void;
}) {
  const violations = Array.isArray(error.details?.violations)
    ? (error.details.violations as PolicyViolationItem[])
    : [];

  if (error.code === 'policy_violation' || error.code === 'blocked') {
    return (
      <div
        role="alert"
        className="rounded-xl border border-block-border border-l-4 border-l-block-solid bg-block-bg/65 p-3.5 text-meta"
      >
        <p className="flex items-center gap-2 font-semibold text-block">
          <ShieldAlert className="size-4 shrink-0" aria-hidden="true" />
          <span>Blocked by a hard policy</span>
        </p>
        <p className="mt-1 text-ink">{error.message}</p>
        {violations.length > 0 && (
          <ul className="m-0 mt-2 list-disc space-y-1 pl-5 text-ink">
            {violations.map((v) => (
              <li key={`${v.policy_id}:${v.reason}`}>
                <strong>{policyTitle(v.policy_id)}:</strong> {engineText(v.reason)}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-micro text-muted">
          Hard policies always take precedence. Nothing was recorded or sent.
        </p>
      </div>
    );
  }

  if (error.code === 'creator_consent_required') {
    return (
      <div
        role="alert"
        className="rounded-xl border border-block-border border-l-4 border-l-block-solid bg-block-bg/65 p-3.5 text-meta"
      >
        <p className="flex items-center gap-2 font-semibold text-block">
          <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          <span>Creator consent confirmation required</span>
        </p>
        <p className="mt-1 text-ink">{error.message}</p>
        <p className="mt-1 text-muted">
          Check the confirmation box for {parties.creatorName} above to send{' '}
          <code className="rounded bg-sunk px-1 py-0.5 text-ink">
            creator_consent_confirmed=true
          </code>
          , or cancel until sign-off is obtained.
        </p>
      </div>
    );
  }

  if (error.code === 'decision_stale' || error.code === 'stale') {
    const reason = typeof error.details?.reason === 'string' ? error.details.reason : undefined;
    const reasonDetail =
      reason === 'policy_changed'
        ? 'Active policy rules changed after this decision was generated.'
        : reason === 'state_changed'
          ? 'New deal facts arrived after this decision was generated.'
          : reason === 'superseded_by_newer_decision'
            ? 'A newer decision already replaced this recommendation.'
            : error.message;
    return (
      <div
        role="alert"
        className="rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/70 p-3.5 text-meta text-ink"
      >
        <p className="flex items-center gap-2 font-semibold text-warn">
          <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          <span>This recommendation is out of date</span>
        </p>
        <p className="mt-1">{reasonDetail}</p>
        <div className="mt-3">
          <button
            type="button"
            className="btn btn-primary btn-small"
            disabled={busy}
            onClick={onRecoverStale}
          >
            <RefreshCw className={`size-3.5 ${busy ? 'animate-spin' : ''}`} aria-hidden="true" />
            <span>Refresh recommendation</span>
          </button>
        </div>
      </div>
    );
  }

  if (error.code === 'decision_already_finalized' || error.code === 'closed') {
    const status = typeof error.details?.status === 'string' ? error.details.status : 'finalized';
    return (
      <div
        role="alert"
        className="rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/70 p-3.5 text-meta text-ink"
      >
        <p className="font-semibold text-warn">Decision already finalized ({status})</p>
        <p className="mt-1">{error.message}</p>
        <div className="mt-3">
          <button type="button" className="btn btn-small" onClick={onRecoverFinalized}>
            View finalized state
          </button>
        </div>
      </div>
    );
  }

  return (
    <div
      role="alert"
      className="rounded-xl border border-block-border border-l-4 border-l-block-solid bg-block-bg/65 p-3.5 text-meta"
    >
      <p className="font-semibold text-block">
        {error.code === 'unreachable'
          ? 'Could not reach the Tempo server'
          : error.code === 'invalid_preference_scope'
            ? 'Invalid preference scope'
            : 'Could not record feedback'}
      </p>
      <p className="mt-1 text-ink">{error.message}</p>
      <p className="mt-1 text-micro text-muted">Nothing was recorded or sent.</p>
    </div>
  );
}
