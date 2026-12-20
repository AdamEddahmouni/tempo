/**
 * W17 rescue simulator: a compact, read-only hypothetical negotiation explorer.
 *
 * This component is deliberately not wired into the shared application. It
 * consumes the generated DealDetailResponse / Decision / Event contracts, calls
 * an injected ``simulate`` function and renders the result. It never submits an
 * event, records a decision, changes a preference or sends anything.
 */
import {
  ArrowRight,
  Check,
  Info,
  Lock,
  RotateCcw,
  Sparkles,
  TriangleAlert,
} from 'lucide-react';
import { useId, useState, type FormEvent, type ReactNode } from 'react';
import {
  buildChanges,
  conditionStatusLabel,
  conditionStatusTone,
  directionLabel,
  EMPTY_FORM,
  money,
  shortHash,
  snapshotSignature,
  type SimulationForm,
} from './format';
import type {
  ConditionDelta,
  RescueSimulatorProps,
  SimulationCondition,
  SimulationRequest,
  SimulationResultView,
} from './types';

const provenanceLabels = {
  live: 'Live data',
  'contract-fixture': 'Demo data',
  illustrative: 'Illustrative',
  recomputed: 'Recomputed here',
} as const;

interface Preview {
  snapshotKey: string;
  changesKey: string;
  result: SimulationResultView;
}

function when(value: string | null | undefined): string {
  if (!value) return 'not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

function Fact({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-micro font-semibold tracking-[0.04em] text-muted uppercase">
        {label}
      </dt>
      <dd className="m-0 mt-0.5 break-words text-meta text-ink">{value}</dd>
    </div>
  );
}

function Tag({ tone, children }: { tone: string; children: ReactNode }) {
  return <span className={`tag${tone === 'plain' ? '' : ` tag-${tone}`}`}>{children}</span>;
}

function ConditionRow({ condition }: { condition: SimulationCondition }) {
  return (
    <li className="min-w-0 rounded-lg border border-line bg-sunk/60 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Tag tone={conditionStatusTone[condition.status]}>
          {conditionStatusLabel[condition.status]}
        </Tag>
        <span className="font-semibold text-ink">{condition.label}</span>
        {condition.hypothetical && <Tag tone="accent">Hypothetical</Tag>}
      </div>
      <p className="mt-1.5 text-meta text-muted">{condition.detail}</p>
    </li>
  );
}

function DeltaRow({ delta }: { delta: ConditionDelta }) {
  return (
    <li className="flex min-w-0 flex-wrap items-center gap-2 text-meta">
      <span className="font-semibold text-ink">{delta.label}</span>
      <Tag tone={conditionStatusTone[delta.before]}>{conditionStatusLabel[delta.before]}</Tag>
      <ArrowRight className="size-3.5 text-muted" aria-hidden="true" />
      <Tag tone={conditionStatusTone[delta.after]}>{conditionStatusLabel[delta.after]}</Tag>
      <span className="text-muted">{directionLabel[delta.direction] ?? delta.direction}</span>
    </li>
  );
}

function Guard({ ok, children }: { ok: boolean; children: ReactNode }) {
  return (
    <li className={`inline-flex items-center gap-1.5 ${ok ? 'text-pass' : 'text-block'}`}>
      {ok ? (
        <Check className="size-3.5" aria-hidden="true" />
      ) : (
        <TriangleAlert className="size-3.5" aria-hidden="true" />
      )}
      {children}
    </li>
  );
}

function EngineSummary({ replay }: { replay: NonNullable<SimulationResultView['engine_result']> }) {
  const failing = replay.checks_after.filter((check) => !check.passed);
  return (
    <section className="sheet mt-4 p-5 sm:p-6" aria-labelledby="engine-title">
      <div className="flex flex-wrap items-center gap-2">
        <p className="eyebrow">Recalculated engine result</p>
        <Tag tone="info">policy stage only</Tag>
      </div>
      <h3 id="engine-title" className="mt-0.5">
        Hard-policy replay
      </h3>
      <p className="mt-1.5 text-meta text-muted">
        {replay.engine_name} · {replay.policy_version} · {replay.rule_ids.length} rules ·{' '}
        {replay.stage_scope}
      </p>
      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
        <Fact label="Blocked before" value={replay.blocked_before.length} />
        <Fact label="Blocked after" value={replay.blocked_after.length} />
        <Fact
          label="Newly unblocked"
          value={replay.newly_unblocked.length > 0 ? replay.newly_unblocked.join(', ') : 'none'}
        />
        <Fact
          label="Newly blocked"
          value={replay.newly_blocked.length > 0 ? replay.newly_blocked.join(', ') : 'none'}
        />
      </dl>
      {replay.baseline_matches_submitted === false && (
        <p className="mt-4 rounded-lg border border-warn-border bg-warn-bg/70 p-3 text-meta text-warn">
          The submitted decision&apos;s checks differ from this sandbox replay. The snapshot may not
          carry every persisted policy, so treat the comparison as indicative.
        </p>
      )}
      {failing.length === 0 ? (
        <p className="mt-4 text-meta text-pass">
          No hard-policy block remains for the replayed proposals.
        </p>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="table">
            <caption className="sr-only">
              Hard-policy checks that still fail for the hypothetical package
            </caption>
            <thead>
              <tr>
                <th scope="col">Option</th>
                <th scope="col">Rule</th>
                <th scope="col">Severity</th>
                <th scope="col">Why it fails</th>
              </tr>
            </thead>
            <tbody>
              {failing.map((check) => (
                <tr key={`${check.candidate_id}:${check.policy_id}`}>
                  <th scope="row">{check.candidate_label}</th>
                  <td className="whitespace-nowrap">{check.policy_id}</td>
                  <td>{check.severity}</td>
                  <td>{check.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function PreviewResult({
  result,
  inputsChanged,
}: {
  result: SimulationResultView;
  inputsChanged: boolean;
}) {
  const engineBacked = result.mode === 'isolated_policy_replay';
  return (
    <section className="mt-4 space-y-4" aria-labelledby="preview-title">
      <p className="sr-only" role="status">
        Hypothetical preview ready.
      </p>
      <div className="sheet p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          <Tag tone={engineBacked ? 'pass' : 'warn'}>
            {engineBacked ? 'Engine-backed policy replay' : 'Commercial preview only'}
          </Tag>
          <Tag tone="info">Delivery tier {result.delivery_tier}</Tag>
          <span className="text-micro text-muted">
            Snapshot {result.original_state_id} · evaluated {when(result.evaluated_at)}
          </span>
        </div>
        <h3 id="preview-title" className="mt-2">
          Hypothetical result
        </h3>
        <p className="mt-1.5 text-meta text-muted">{result.stage_scope}</p>
        {!engineBacked && (
          <p className="mt-2 text-meta text-warn">
            No engine replay ran for this preview: it summarizes commercial conditions only.
          </p>
        )}
        {result.stale && (
          <div className="mt-3 rounded-lg border border-warn-border bg-warn-bg/70 p-3 text-meta text-warn">
            <p className="font-semibold">This preview is based on a stale snapshot.</p>
            <ul className="m-0 mt-1 list-disc space-y-0.5 pl-5">
              {result.stale_reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </div>
        )}
        {inputsChanged && (
          <p className="mt-3 text-meta text-warn">
            The inputs changed since this preview ran. It still describes the earlier inputs; run
            it again to compare.
          </p>
        )}

        <div className="mt-4 grid gap-4 wide:grid-cols-2">
          <div className="min-w-0">
            <h4 className="text-meta font-semibold text-ink">Conditions affected</h4>
            {result.conditions_affected.length === 0 ? (
              <p className="mt-1.5 text-meta text-muted">
                No condition changed under these assumptions.
              </p>
            ) : (
              <ul className="m-0 mt-2 list-none space-y-2 p-0">
                {result.conditions_affected.map((delta) => (
                  <DeltaRow key={delta.condition} delta={delta} />
                ))}
              </ul>
            )}
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h4 className="text-meta font-semibold text-ink">Assumptions applied</h4>
              <Tag tone="accent">Hypothetical</Tag>
            </div>
            {result.changes_applied.length === 0 ? (
              <p className="mt-1.5 text-meta text-muted">Nothing was changed.</p>
            ) : (
              <ul className="m-0 mt-2 list-none space-y-1 p-0 text-meta text-muted">
                {result.changes_applied.map((change) => (
                  <li key={change.field} className="break-words">
                    <span className="text-ink">{change.label}:</span>{' '}
                    {String(change.before ?? 'not on record')} <ArrowRight className="inline size-3" aria-hidden="true" />{' '}
                    {String(change.after)}
                    {change.unit ? ` (${change.unit})` : ''}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      <div className="sheet p-5 sm:p-6" aria-labelledby="unresolved-title">
        <h3 id="unresolved-title">Still unresolved</h3>
        {result.conditions_unresolved.length === 0 ? (
          <p className="mt-1.5 text-meta text-pass">
            Every summarized condition is satisfied for this hypothetical package. This is not an
            approval: consent, disclosure and authority still come from the record.
          </p>
        ) : (
          <ul className="m-0 mt-3 list-none space-y-2 p-0">
            {result.conditions_unresolved.map((condition) => (
              <ConditionRow key={condition.id} condition={condition} />
            ))}
          </ul>
        )}
      </div>

      {result.engine_result && <EngineSummary replay={result.engine_result} />}

      <div className="sheet p-5 sm:p-6">
        <h3>What this preview does not do</h3>
        <ul className="m-0 mt-2 flex list-none flex-wrap gap-x-4 gap-y-2 p-0 text-micro">
          <Guard ok={result.guards.state_preserved}>Deal state unchanged</Guard>
          <Guard ok={result.guards.preference_state_unchanged}>Preferences unchanged</Guard>
          <Guard ok={!result.guards.decision_recorded}>No decision recorded</Guard>
          <Guard ok={!result.guards.external_action_taken}>Nothing sent</Guard>
          <Guard ok={result.guards.paid_calls === 0}>No paid calls</Guard>
        </ul>
        {result.warnings.length > 0 && (
          <div className="mt-4">
            <h4 className="text-meta font-semibold text-warn">Warnings</h4>
            <ul className="m-0 mt-1 list-disc space-y-1 pl-5 text-meta text-muted">
              {result.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="mt-4 flex flex-wrap gap-4">
          <details className="min-w-0 flex-1">
            <summary className="cursor-pointer text-meta font-semibold text-ink">
              Assumptions ({result.assumptions.length})
            </summary>
            <ul className="m-0 mt-2 list-disc space-y-1 pl-5 text-meta text-muted">
              {result.assumptions.map((assumption) => (
                <li key={assumption}>{assumption}</li>
              ))}
            </ul>
          </details>
          <details className="min-w-0 flex-1">
            <summary className="cursor-pointer text-meta font-semibold text-ink">
              Limitations ({result.limitations.length})
            </summary>
            <ul className="m-0 mt-2 list-disc space-y-1 pl-5 text-meta text-muted">
              {result.limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          </details>
          {result.evidence.length > 0 && (
            <details className="min-w-0 flex-1">
              <summary className="cursor-pointer text-meta font-semibold text-ink">
                Evidence quotes ({result.evidence.length})
              </summary>
              <ul className="m-0 mt-2 list-none space-y-2 pl-0 text-meta text-muted">
                {result.evidence.map((ref) => (
                  <li key={`${ref.event_id}:${ref.quote}`} className="break-words">
                    <q className="said text-ink">{ref.quote}</q>{' '}
                    <span className="text-micro">({ref.event_id})</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      </div>
    </section>
  );
}

export function RescueSimulator({
  detail,
  decision,
  events,
  stale,
  provenance,
  simulate,
  onReset,
}: RescueSimulatorProps) {
  const budgetId = useId();
  const usageId = useId();
  const paidId = useId();
  const exclusivityId = useId();
  const carveoutId = useId();

  const [form, setForm] = useState<SimulationForm>(EMPTY_FORM);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  const [preview, setPreview] = useState<Preview>();

  const stateHash = detail.state.state_hash ?? null;
  const snapshotKey = snapshotSignature({
    dealId: detail.deal.id,
    decisionId: decision.id,
    stateHash,
    reconstructedAt: detail.state.reconstructed_at,
  });
  const currentChangesKey = JSON.stringify(buildChanges(form).changes);
  const outdated = preview !== undefined && preview.snapshotKey !== snapshotKey;
  const inputsChanged =
    preview !== undefined && !outdated && preview.changesKey !== currentChangesKey;
  const shown = outdated ? undefined : preview?.result;

  const latestEvent = [...events].sort(
    (left, right) => Date.parse(right.occurred_at) - Date.parse(left.occurred_at),
  )[0];
  const blockedOptions = new Set(
    (decision.checks ?? [])
      .filter((check) => !check.passed && check.severity === 'block')
      .map((check) => check.candidate_id),
  );

  const update = <K extends keyof SimulationForm>(key: K, value: SimulationForm[K]) =>
    setForm((current) => ({ ...current, [key]: value }));

  const reset = () => {
    setForm(EMPTY_FORM);
    setPreview(undefined);
    setError(undefined);
    onReset?.();
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (stale) return;
    const { changes, errors } = buildChanges(form);
    if (errors.length > 0) {
      setError(errors.join(' '));
      return;
    }
    const request: SimulationRequest = {
      changes,
      snapshot: {
        deal_id: detail.deal.id,
        decision_id: decision.id,
        state_hash: stateHash,
        captured_at: detail.state.reconstructed_at,
      },
    };
    setPending(true);
    setError(undefined);
    try {
      const result = await simulate(request);
      setPreview({ snapshotKey, changesKey: JSON.stringify(changes), result });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The preview could not be computed.');
    } finally {
      setPending(false);
    }
  };

  return (
    <section aria-labelledby="rescue-simulator-title" className="min-w-0">
      <header className="sheet-accent p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-2 text-meta">
          <Tag tone="accent">Rescue simulator</Tag>
          <Tag tone="info">{provenanceLabels[provenance]}</Tag>
          <span className="text-muted">
            Hypothetical only: nothing is saved, sent or approved.
          </span>
        </div>
        <h2 id="rescue-simulator-title" className="mt-2">
          What if the terms changed?
        </h2>
        <p className="mt-2 text-lead text-ink/95">
          Change one commercial assumption and see which requirements stay unresolved. The deal
          itself is never touched.
        </p>
        {stale && (
          <div
            role="status"
            className="mt-4 flex items-start gap-3 rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/80 p-4"
          >
            <TriangleAlert className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden="true" />
            <div>
              <p className="font-semibold text-warn">This decision is out of date</p>
              <p className="mt-0.5 text-meta text-ink">
                New information or a policy change arrived after it was written. The preview is
                disabled until the decision is refreshed, so an old snapshot cannot be mistaken
                for the current deal.
              </p>
            </div>
          </div>
        )}
      </header>

      <div className="mt-4 grid items-start gap-4 wide:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div className="min-w-0 space-y-4">
          <section className="sheet p-5 sm:p-6" aria-labelledby="facts-title">
            <p className="eyebrow">Current record</p>
            <h3 id="facts-title" className="mt-0.5">
              What is on the deal today
            </h3>
            <dl className="mt-4 grid gap-3 sm:grid-cols-2">
              <Fact
                label="Deal value"
                value={money(detail.deal.value_cents, detail.deal.currency)}
              />
              <Fact
                label="Stage and status"
                value={`${detail.state.stage.replaceAll('_', ' ')} · ${detail.state.status}`}
              />
              <Fact
                label="Primary blocker"
                value={
                  decision.diagnosis.primary_code
                    ? decision.diagnosis.primary_code.replaceAll('_', ' ')
                    : decision.diagnosis.status.replaceAll('_', ' ')
                }
              />
              <Fact label="Blocked options" value={blockedOptions.size} />
              <Fact
                label="State hash"
                value={<span className="font-mono">{shortHash(stateHash)}</span>}
              />
              <Fact
                label="Record read"
                value={
                  events.length === 0
                    ? 'no events'
                    : `${events.length} events, latest ${when(latestEvent?.occurred_at)}`
                }
              />
            </dl>
            <p className="mt-4 text-meta text-muted">
              These are recorded facts. The assumptions on the right are not saved and do not
              change them.
            </p>
          </section>

          <form className="sheet border-l-4 border-l-accent p-5 sm:p-6" onSubmit={submit}>
            <div className="flex flex-wrap items-center gap-2">
              <p className="eyebrow">Hypothetical inputs</p>
              <Tag tone="accent">Not saved</Tag>
            </div>
            <h3 className="mt-0.5">Explore a different package</h3>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="text-meta font-semibold text-ink" htmlFor={budgetId}>
                  Brand budget (USD)
                </label>
                <input
                  id={budgetId}
                  className="field mt-1"
                  inputMode="decimal"
                  min={0}
                  placeholder="e.g. 13000"
                  step="0.01"
                  type="number"
                  value={form.brandBudget}
                  onChange={(event) => update('brandBudget', event.target.value)}
                />
                <p className="mt-1 text-micro text-muted">
                  A ceiling only: it does not raise the current offer.
                </p>
              </div>
              <div>
                <label className="text-meta font-semibold text-ink" htmlFor={usageId}>
                  Usage duration (days)
                </label>
                <input
                  id={usageId}
                  className="field mt-1"
                  inputMode="numeric"
                  min={0}
                  placeholder="e.g. 90"
                  step={1}
                  type="number"
                  value={form.usageDuration}
                  onChange={(event) => update('usageDuration', event.target.value)}
                />
                <p className="mt-1 text-micro text-muted">
                  How long the brand may use the content.
                </p>
              </div>
              <div>
                <label className="text-meta font-semibold text-ink" htmlFor={paidId}>
                  Paid-media usage
                </label>
                <select
                  id={paidId}
                  className="field mt-1"
                  value={form.paidUsage}
                  onChange={(event) =>
                    update('paidUsage', event.target.value as SimulationForm['paidUsage'])
                  }
                >
                  <option value="unchanged">Keep the recorded position</option>
                  <option value="included">Include paid usage</option>
                  <option value="removed">Remove paid usage</option>
                </select>
                <p className="mt-1 text-micro text-muted">
                  Removing is hypothetical; the record keeps its own terms.
                </p>
              </div>
              <div>
                <label className="text-meta font-semibold text-ink" htmlFor={exclusivityId}>
                  Exclusivity duration (days)
                </label>
                <input
                  id={exclusivityId}
                  className="field mt-1"
                  inputMode="numeric"
                  min={0}
                  placeholder="e.g. 20"
                  step={1}
                  type="number"
                  value={form.exclusivityDuration}
                  onChange={(event) => update('exclusivityDuration', event.target.value)}
                />
                <p className="mt-1 text-micro text-muted">0 means no exclusivity.</p>
              </div>
              <div className="sm:col-span-2">
                <label className="text-meta font-semibold text-ink" htmlFor={carveoutId}>
                  Existing-partner carve-out
                </label>
                <input
                  id={carveoutId}
                  className="field mt-1"
                  maxLength={120}
                  placeholder="e.g. Nike"
                  type="text"
                  value={form.carveout}
                  onChange={(event) => update('carveout', event.target.value)}
                />
                <p className="mt-1 text-micro text-muted">
                  A partner the brand would exclude from exclusivity, in this assumption only.
                </p>
              </div>
            </div>

            {error && (
              <p role="alert" className="mt-4 rounded-lg border border-block-border bg-block-bg/70 p-3 text-meta text-block">
                {error}
              </p>
            )}

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <button type="submit" className="btn btn-primary" disabled={pending || stale}>
                <Sparkles className="size-4" aria-hidden="true" />
                {pending ? 'Computing…' : 'Preview this package'}
              </button>
              <button type="button" className="btn btn-quiet" onClick={reset}>
                <RotateCcw className="size-4" aria-hidden="true" />
                Reset
              </button>
              <span className="inline-flex items-center gap-1 text-micro text-muted">
                <Lock className="size-3" aria-hidden="true" />
                Read-only
              </span>
            </div>
          </form>
        </div>

        <div className="min-w-0">
          {outdated && (
            <div
              role="status"
              className="rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/80 p-4 text-meta text-ink"
            >
              <p className="font-semibold text-warn">This preview is outdated</p>
              <p className="mt-0.5">
                The deal or decision changed after it was computed. It is hidden rather than shown
                as if it still described the deal; run it again.
              </p>
            </div>
          )}
          {shown ? (
            <PreviewResult result={shown} inputsChanged={inputsChanged} />
          ) : (
            !outdated && (
              <div className="rounded-xl border border-dashed border-line bg-sunk/50 p-5 sm:p-6">
                <div className="flex items-center gap-2 text-muted">
                  <Info className="size-4" aria-hidden="true" />
                  <p className="eyebrow m-0">Nothing previewed yet</p>
                </div>
                <p className="mt-2 text-meta text-muted">
                  Change an assumption and preview it. You will see which conditions move, which
                  stay unresolved and exactly which hard-policy checks still fail.
                </p>
              </div>
            )
          )}
        </div>
      </div>
    </section>
  );
}
