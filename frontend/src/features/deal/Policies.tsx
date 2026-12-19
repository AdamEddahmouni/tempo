/**
 * Policies: clearly separates fixed hard safety safeguards from configurable agency preferences.
 * Every save goes through PUT /api/policies, which enforces server-authoritative bounds and
 * rejects unsupported types, malformed params, or weakened hard rules.
 */
import { CheckCircle2, RefreshCw, Shield, Sliders } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import type { Policy } from '../../api/contracts.gen';
import type {
  EffectivePoliciesResponse,
  EffectivePolicyCatalogEntry,
} from '../../api/source';
import { SourceError } from '../../api/source';
import { useDesk } from '../../app/store';
import { Loading } from '../../components/AsyncState';
import { StatusTag } from '../../components/StatusTag';

interface Draft {
  params: Record<string, string>;
  enabled: boolean;
  severity: 'warn' | 'block';
}

type PolicyFilter = 'all' | 'advisory' | 'hard';

function draftFor(entry: EffectivePolicyCatalogEntry, effective?: Policy): Draft {
  const params: Record<string, string> = {};
  for (const param of entry.params) {
    const value = effective?.params?.[param.name] ?? param.default;
    params[param.name] = value === null || value === undefined ? '' : String(value);
  }
  return {
    params,
    enabled: effective?.enabled ?? true,
    severity:
      (effective?.severity as Draft['severity'] | undefined) ?? (entry.hard ? 'block' : 'warn'),
  };
}

const dirty = (a: Draft, b: Draft) => JSON.stringify(a) !== JSON.stringify(b);

export function Policies({ dealId }: { dealId: string }) {
  const { source, refresh, pin, announce } = useDesk();
  const live = source.kind === 'http';
  const [view, setView] = useState<EffectivePoliciesResponse>();
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string>();
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [saving, setSaving] = useState<string>();
  const [saveError, setSaveError] = useState<{
    rule: string;
    message: string;
    supported?: string[];
  }>();
  const [notice, setNotice] = useState<string>();
  const [rerunning, setRerunning] = useState(false);
  const [filter, setFilter] = useState<PolicyFilter>('all');

  const load = useCallback(async () => {
    if (!live) return;
    setLoading(true);
    setLoadError(undefined);
    try {
      const next = await source.getEffectivePolicies(dealId);
      setView(next);
      setDrafts(
        Object.fromEntries(
          next.catalog.map((entry) => [
            entry.rule_key,
            draftFor(entry, next.effective.find((p) => p.rule_key === entry.rule_key)),
          ]),
        ),
      );
    } catch (cause) {
      setLoadError(cause instanceof Error ? cause.message : 'The policies could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [dealId, live, source]);

  useEffect(() => {
    void load();
  }, [load]);

  const ignored = useMemo(
    () => (view?.statuses ?? []).filter((status) => status.status === 'ignored'),
    [view],
  );
  const contradicted = useMemo(
    () => (view?.statuses ?? []).filter((status) => status.note.includes('contradict')),
    [view],
  );

  const save = async (entry: EffectivePolicyCatalogEntry) => {
    const draft = drafts[entry.rule_key];
    if (!draft || !view) return;
    const existing = view.effective.find((p) => p.rule_key === entry.rule_key);
    const params: Record<string, string | number> = {};
    for (const param of entry.params) {
      const raw = draft.params[param.name]?.trim() ?? '';
      if (raw === '') continue;
      const value = param.kind === 'text' ? raw : Number(raw);
      if (param.kind !== 'text') {
        if (!Number.isFinite(value)) {
          setSaveError({ rule: entry.rule_key, message: `${param.name} must be a whole number.` });
          return;
        }
        if (Number(value) < param.minimum || Number(value) > param.maximum) {
          setSaveError({
            rule: entry.rule_key,
            message: `${param.name} must be between ${param.minimum} and ${param.maximum}.`,
          });
          return;
        }
      }
      params[param.name] = value;
    }
    const policy: Policy = {
      id: existing?.id ?? `pol_ui_${entry.rule_key}`,
      scope: existing?.scope ?? 'deal',
      scope_id: existing?.scope_id ?? dealId,
      rule_key: entry.rule_key,
      params,
      severity: entry.hard ? 'block' : draft.severity,
      enabled: entry.hard ? true : draft.enabled,
    };
    setSaving(entry.rule_key);
    setSaveError(undefined);
    setNotice(undefined);
    try {
      await source.updatePolicy(policy);
      await load();
      refresh();
      setNotice(
        `Saved ${entry.title}. Recommendations made before this change are now out of date. Run the recommendation again to apply it.`,
      );
    } catch (cause) {
      const details = cause instanceof SourceError ? cause.details : undefined;
      const supported = details?.supported;
      setSaveError({
        rule: entry.rule_key,
        message: cause instanceof Error ? cause.message : 'The policy was rejected.',
        supported: Array.isArray(supported) ? supported.map(String) : undefined,
      });
    } finally {
      setSaving(undefined);
    }
  };

  const rerun = async () => {
    setRerunning(true);
    setNotice(undefined);
    try {
      const decision = await source.runDecision(dealId);
      pin(dealId, decision.id);
      refresh();
      announce('Recommendation updated with the current policies.');
      setNotice(
        `Ran the recommendation again with the current policies (${decision.policy_version ?? 'current'}).`,
      );
    } catch (cause) {
      setNotice(cause instanceof Error ? cause.message : 'The recommendation could not be run again.');
    } finally {
      setRerunning(false);
    }
  };

  if (!live) {
    return (
      <section className="sheet p-5 sm:p-6" aria-labelledby="policies-title">
        <p className="eyebrow">Guardrails</p>
        <h2 id="policies-title" className="mt-0.5">
          Policies
        </h2>
        <p className="mt-2 text-meta text-muted">
          Policy editing is available against the live API. The fixture demo has no running engine
          to enforce a change, so no policy controls are shown here.
        </p>
      </section>
    );
  }

  if (!view) {
    return (
      <section className="sheet p-5 sm:p-6" aria-labelledby="policies-title">
        <p className="eyebrow">Guardrails</p>
        <h2 id="policies-title" className="mt-0.5">
          Policies
        </h2>
        {loadError ? (
          <div role="alert" className="mt-3 rounded-lg border border-block-border bg-block-bg/50 p-3.5 text-block">
            <p>{loadError}</p>
            <button type="button" className="btn mt-3" onClick={() => void load()}>
              Try again
            </button>
          </div>
        ) : (
          <div className="mt-3">
            <Loading what="the policies" rows={2} />
          </div>
        )}
      </section>
    );
  }

  const advisoryEntries = view.catalog.filter((e) => !e.hard);
  const tunableHardEntries = view.catalog.filter((e) => e.hard && e.params.length > 0);
  const lockedHardEntries = view.catalog.filter((e) => e.hard && e.params.length === 0);
  const totalHard = tunableHardEntries.length + lockedHardEntries.length;

  const renderPolicyFieldset = (entry: EffectivePolicyCatalogEntry, compactLocked = false) => {
    const existing = view.effective.find((p) => p.rule_key === entry.rule_key);
    const draft = drafts[entry.rule_key] ?? draftFor(entry, existing);
    const changed = dirty(draft, draftFor(entry, existing));
    const busy = saving === entry.rule_key;
    const isEditable = !entry.hard || entry.params.length > 0;

    return (
      <fieldset
        key={entry.rule_key}
        className={`rounded-xl border p-4 transition-colors ${
          entry.hard
            ? 'border-line bg-sunk/65'
            : changed
              ? 'border-accent-border bg-accent-bg/25'
              : 'border-line bg-sunk/75'
        }`}
      >
        <legend className="flex flex-wrap items-center gap-2 px-1 text-body font-semibold text-ink">
          <span>{entry.title}</span>
          <span className="sr-only">
            {entry.hard ? '· hard safety rule' : '· advisory'}
          </span>
        </legend>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            {entry.hard ? (
              <StatusTag tone="block">Hard safeguard</StatusTag>
            ) : (
              <StatusTag tone={draft.enabled ? 'accent' : 'plain'}>
                Agency preference{!draft.enabled ? ' (off)' : ''}
              </StatusTag>
            )}
            {existing && (
              <span className="rounded border border-line bg-surface px-1.5 py-0.5 text-micro text-muted">
                {existing.scope}
                {existing.scope_id ? `: ${existing.scope_id}` : ''}
              </span>
            )}
          </div>
          {!existing && (
            <span className="text-micro text-subtle">Built-in default</span>
          )}
        </div>

        <p className="mt-2 text-meta text-muted">{entry.description}</p>

        {entry.params.length > 0 && (
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {entry.params.map((param) => (
              <label key={param.name} className="block text-meta">
                <span className="font-medium text-ink">{param.description}</span>
                <input
                  className="field mt-1.5"
                  type={param.kind === 'text' ? 'text' : 'number'}
                  min={param.kind === 'text' ? undefined : param.minimum}
                  max={param.kind === 'text' ? undefined : param.maximum}
                  value={draft.params[param.name] ?? ''}
                  placeholder={param.default === null ? 'Not set' : `Default ${param.default}`}
                  onChange={(event) =>
                    setDrafts((current) => ({
                      ...current,
                      [entry.rule_key]: {
                        ...draft,
                        params: { ...draft.params, [param.name]: event.target.value },
                      },
                    }))
                  }
                />
                <span className="mt-1 block text-micro text-subtle tabular-nums">
                  {param.kind === 'text'
                    ? `${param.minimum}–${param.maximum} characters`
                    : `${param.minimum}–${param.maximum}${param.unit ? ` ${param.unit}` : ''} · ${param.stricter} is stricter`}
                </span>
              </label>
            ))}
          </div>
        )}

        {!entry.hard && (
          <div className="mt-3.5 flex flex-wrap items-center gap-4 border-t border-line/70 pt-3 text-meta">
            <label className="inline-flex min-h-9 cursor-pointer items-center gap-2 font-medium text-ink">
              <input
                type="checkbox"
                checked={draft.enabled}
                className="size-4 accent-[var(--color-accent)]"
                onChange={(event) =>
                  setDrafts((current) => ({
                    ...current,
                    [entry.rule_key]: { ...draft, enabled: event.target.checked },
                  }))
                }
              />
              <span>Enabled</span>
            </label>
            <label className="inline-flex items-center gap-2 text-muted">
              <span>Severity</span>
              <select
                className="field !w-auto py-1 text-meta"
                value={draft.severity}
                onChange={(event) =>
                  setDrafts((current) => ({
                    ...current,
                    [entry.rule_key]: {
                      ...draft,
                      severity: event.target.value as Draft['severity'],
                    },
                  }))
                }
              >
                <option value="warn">Warn</option>
                <option value="block">Block</option>
              </select>
            </label>
          </div>
        )}

        {entry.hard && (
          <p className="mt-2.5 text-micro text-muted">
            Mandatory safety policy: it cannot be disabled or downgraded.
          </p>
        )}

        {saveError?.rule === entry.rule_key && (
          <div
            role="alert"
            className="mt-3 rounded-lg border border-block-border bg-block-bg/65 p-3 text-meta text-block"
          >
            <p className="font-medium">{saveError.message}</p>
            {saveError.supported && (
              <p className="mt-1 text-micro text-ink">
                Supported: {saveError.supported.join(', ')}
              </p>
            )}
          </div>
        )}

        {isEditable && !compactLocked && (
          <div className="mt-3.5 flex items-center gap-3">
            <button
              type="button"
              className={`btn btn-small ${changed ? 'btn-primary' : 'btn-quiet'}`}
              disabled={!changed || busy || saving !== undefined}
              onClick={() => void save(entry)}
            >
              {busy ? 'Saving…' : `Save ${entry.title}`}
            </button>
            {changed && <span className="text-micro text-accent-bright">Unsaved change</span>}
          </div>
        )}
      </fieldset>
    );
  };

  return (
    <section className="sheet p-5 sm:p-6" aria-labelledby="policies-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">Guardrails &amp; preferences</p>
          <h2 id="policies-title" className="mt-0.5">
            Policies
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-meta">
          <StatusTag tone={view.enforced_by_engine ? 'pass' : 'warn'}>
            {view.enforced_by_engine
              ? `Enforced by ${view.engine}`
              : 'Not enforced by the running engine'}
          </StatusTag>
          <span className="rounded-md border border-line bg-sunk px-2 py-0.5 text-micro text-muted tabular-nums">
            {view.policy_version}
          </span>
        </div>
      </div>

      <p className="mt-2 text-meta text-muted">
        Hard safety rules can only be tightened. Advisory rules can be tuned or turned off. A saved
        change makes earlier decisions stale.
      </p>

      {/* Filter Tabs */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
        <div className="pill-group" role="group" aria-label="Filter policies">
          <button
            type="button"
            className="pill"
            aria-pressed={filter === 'all'}
            onClick={() => setFilter('all')}
          >
            All <span className="tabular-nums text-subtle">{view.catalog.length}</span>
          </button>
          <button
            type="button"
            className="pill"
            aria-pressed={filter === 'advisory'}
            onClick={() => setFilter('advisory')}
          >
            <Sliders className="size-3.5" aria-hidden="true" />
            Agency preferences <span className="tabular-nums text-subtle">{advisoryEntries.length}</span>
          </button>
          <button
            type="button"
            className="pill"
            aria-pressed={filter === 'hard'}
            onClick={() => setFilter('hard')}
          >
            <Shield className="size-3.5" aria-hidden="true" />
            Hard safeguards <span className="tabular-nums text-subtle">{totalHard}</span>
          </button>
        </div>
        {loading && <span className="text-meta text-muted">Refreshing…</span>}
      </div>

      {ignored.length > 0 && (
        <div className="mt-4 rounded-lg border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/65 p-3.5 text-meta">
          <p className="font-semibold text-warn">Stored but not enforced</p>
          <ul className="m-0 mt-1.5 list-none space-y-1 p-0 text-ink">
            {ignored.map((status) => (
              <li key={status.policy_id}>
                <span className="font-medium">{status.rule_key}</span>: {status.note}
              </li>
            ))}
          </ul>
        </div>
      )}

      {contradicted.length > 0 && (
        <div className="mt-4 rounded-lg border border-warn-border bg-warn-bg/45 p-3.5 text-meta">
          <p className="font-semibold text-warn">Contradictory settings resolved</p>
          <ul className="m-0 mt-1.5 list-none space-y-1 p-0 text-ink">
            {contradicted.map((status) => (
              <li key={status.policy_id}>
                <span className="font-medium">{status.rule_key}</span>: {status.note}
              </li>
            ))}
          </ul>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-pass-border bg-pass-bg/55 p-4 text-meta"
        >
          <p className="flex items-start gap-2 text-ink">
            <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-pass" aria-hidden="true" />
            <span>{notice}</span>
          </p>
          <button
            type="button"
            className="btn btn-primary btn-small shrink-0"
            onClick={() => void rerun()}
            disabled={rerunning}
          >
            <RefreshCw className={`size-3.5 ${rerunning ? 'animate-spin' : ''}`} aria-hidden="true" />
            <span>{rerunning ? 'Running…' : 'Run the recommendation again'}</span>
          </button>
        </div>
      )}

      {/* Configurable Agency Preferences */}
      {(filter === 'all' || filter === 'advisory') && advisoryEntries.length > 0 && (
        <div className="mt-5">
          <div className="mb-3 flex items-center gap-2">
            <Sliders className="size-4 text-accent-soft" aria-hidden="true" />
            <h3 className="text-body font-semibold text-ink">Agency preferences you can change</h3>
          </div>
          <div className="space-y-3">
            {advisoryEntries.map((entry) => renderPolicyFieldset(entry))}
          </div>
        </div>
      )}

      {/* Hard Safety Safeguards */}
      {(filter === 'all' || filter === 'hard') && totalHard > 0 && (
        <div className="mt-6 border-t border-line pt-5">
          <div className="mb-3 flex items-center gap-2">
            <Shield className="size-4 text-block" aria-hidden="true" />
            <h3 className="text-body font-semibold text-ink">Hard safeguards</h3>
          </div>

          {tunableHardEntries.length > 0 && (
            <div className="space-y-3">
              {tunableHardEntries.map((entry) => renderPolicyFieldset(entry))}
            </div>
          )}

          {lockedHardEntries.length > 0 && (
            <div className={tunableHardEntries.length > 0 ? 'mt-4' : ''}>
              <p className="eyebrow mb-2.5">Always enforced</p>
              <div className="grid gap-3 sm:grid-cols-2">
                {lockedHardEntries.map((entry) => renderPolicyFieldset(entry, true))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
