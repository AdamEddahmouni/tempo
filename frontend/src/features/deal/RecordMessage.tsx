/**
 * "Record a simulated message": writes a real event through the API, then lets the
 * desk show the timeline update, the stale decision and the factual diff.
 * Nothing is emailed or sent to anyone; the API stores the event locally.
 */
import { ArrowRight, CheckCircle2, Send } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import type {
  CreateEventRequest,
  CreateEventResponse,
  EventKind,
  PartyRole,
} from '../../api/contracts.gen';
import { SourceError } from '../../api/source';
import { paths } from '../../app/router';
import { useDesk } from '../../app/store';
import { diffKindLabel } from '../../lib/labels';

type RoleId = 'brand' | 'creator' | 'manager' | 'system';

interface RoleChoice {
  label: string;
  hint: string;
  kind: EventKind;
  actor: PartyRole;
  source: string;
}

const ROLES: Record<RoleId, RoleChoice> = {
  brand: {
    label: 'Brand message',
    hint: 'An inbound email from the brand',
    kind: 'email_inbound',
    actor: 'brand',
    source: 'simulated:brand-email',
  },
  creator: {
    label: 'Creator note',
    hint: 'What the creator told you (internal)',
    kind: 'internal_note',
    actor: 'creator',
    source: 'simulated:creator-note',
  },
  manager: {
    label: 'Internal note',
    hint: 'Your own note; neither side sees it',
    kind: 'internal_note',
    actor: 'manager',
    source: 'simulated:manager-note',
  },
  system: {
    kind: 'system',
    actor: 'system',
    label: 'System note',
    hint: 'A reminder, deadline or status change',
    source: 'simulated:system',
  },
};

const MIN_LENGTH = 10;
const MAX_LENGTH = 4000;

export function RecordMessage({ dealId }: { dealId: string }) {
  const { recordEvent } = useDesk();
  const [role, setRole] = useState<RoleId>('brand');
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; persisted: boolean }>();
  const [saved, setSaved] = useState<CreateEventResponse>();

  const trimmed = text.trim();
  const tooLong = trimmed.length > MAX_LENGTH;
  const tooShort = trimmed.length > 0 && trimmed.length < MIN_LENGTH;
  const canSubmit = trimmed.length >= MIN_LENGTH && !tooLong && !busy;

  const submit = async (formEvent: FormEvent) => {
    formEvent.preventDefault();
    if (!canSubmit) return;
    const choice = ROLES[role];
    const request: CreateEventRequest = {
      occurred_at: new Date().toISOString(),
      kind: choice.kind,
      source: choice.source,
      actor: choice.actor,
      raw_text: trimmed,
      metadata: { simulated: true, entered_via: 'frontend' },
    };
    setBusy(true);
    setError(undefined);
    setSaved(undefined);
    try {
      const result = await recordEvent(dealId, request);
      setSaved(result);
      setText('');
    } catch (cause) {
      // The backend stores the event before re-analysing; say so if only the analysis failed.
      const persisted =
        cause instanceof SourceError && cause.details?.event_persisted === true;
      setError({
        message:
          cause instanceof Error ? cause.message : 'The message could not be recorded.',
        persisted,
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="sheet p-5 sm:p-6" aria-labelledby="record-message-title">
      <p className="eyebrow">New information</p>
      <h2 id="record-message-title" className="mt-0.5">
        Record a simulated message
      </h2>
      <p className="mt-1 text-meta text-muted">
        Writes the message to this deal&apos;s timeline through the API. Nothing is emailed or sent
        to anyone.
      </p>

      <form className="mt-4 space-y-4" onSubmit={submit}>
        <fieldset>
          <legend className="text-meta font-semibold text-ink">Who is it from?</legend>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {(Object.keys(ROLES) as RoleId[]).map((id) => (
              <label
                key={id}
                className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-line bg-sunk/70 p-3 transition-colors hover:border-line-strong has-[:checked]:border-accent-border has-[:checked]:bg-accent-bg/45"
              >
                <input
                  type="radio"
                  name="message-role"
                  value={id}
                  checked={role === id}
                  onChange={() => setRole(id)}
                  className="mt-0.5 accent-[var(--color-accent)]"
                />
                <span className="min-w-0">
                  <span className="block text-meta font-semibold text-ink">{ROLES[id].label}</span>
                  <span className="block text-micro text-muted">{ROLES[id].hint}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <div>
          <label htmlFor="message-text" className="block text-meta font-semibold text-ink">
            Message
          </label>
          <textarea
            id="message-text"
            className="field mt-1.5"
            rows={4}
            value={text}
            onChange={(event) => setText(event.target.value)}
            aria-describedby="message-help"
            aria-invalid={tooShort || tooLong}
            placeholder="Paste or type what the other side said…"
          />
          <p id="message-help" className="mt-1.5 text-meta text-muted tabular-nums">
            {tooShort
              ? `Add a little more detail (at least ${MIN_LENGTH} characters).`
              : tooLong
                ? `Keep it under ${MAX_LENGTH.toLocaleString()} characters.`
                : `${trimmed.length.toLocaleString()} / ${MAX_LENGTH.toLocaleString()} characters.`}
          </p>
        </div>

        <button type="submit" className="btn btn-primary" disabled={!canSubmit}>
          <Send className="size-4" aria-hidden="true" />
          <span>{busy ? 'Recording…' : 'Record message'}</span>
        </button>
      </form>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-block-border border-l-4 border-l-block-solid bg-block-bg/60 p-3.5 text-meta text-block"
        >
          <p className="font-semibold">
            {error.persisted
              ? 'The message was saved; the re-analysis failed.'
              : 'The message was not recorded.'}
          </p>
          <p className="mt-1 text-ink">{error.message}</p>
          {error.persisted && (
            <p className="mt-1 text-muted">
              The event is already in the timeline. Reload the deal, then run the decision again.
            </p>
          )}
        </div>
      )}

      {saved && (
        <div
          role="status"
          className="mt-4 rounded-lg border border-pass-border border-l-4 border-l-pass-solid bg-pass-bg/55 p-4"
        >
          <p className="flex items-center gap-2 font-semibold text-pass">
            <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
            <span>Recorded. The timeline and decision state were updated.</span>
          </p>
          {saved.diff ? (
            <DiffSummary response={saved} />
          ) : (
            <p className="mt-1.5 text-meta text-muted">
              There was no earlier recommendation to compare with. Get a recommendation to see its effect.
            </p>
          )}
          <p className="mt-3">
            <a className="link text-meta" href={paths.decision(dealId)}>
              <span>Review the updated decision</span>
              <ArrowRight className="size-3.5" aria-hidden="true" />
            </a>
          </p>
        </div>
      )}
    </section>
  );
}

function DiffSummary({ response }: { response: CreateEventResponse }) {
  const diff = response.diff;
  if (!diff) return null;
  const facts = diff.fact_changes?.length ?? 0;
  const blockers = diff.blocker_changes?.length ?? 0;
  const ranking = diff.ranking_changes?.length ?? 0;
  return (
    <div className="mt-2 text-meta text-ink">
      <p className="tabular-nums">
        <span className="font-semibold text-accent-bright">{diffKindLabel(diff.change_kind)}</span>{' '}
        re-evaluation against the previous decision: {facts} fact change{facts === 1 ? '' : 's'},{' '}
        {blockers} blocker change{blockers === 1 ? '' : 's'}, {ranking} ranking change
        {ranking === 1 ? '' : 's'}.
      </p>
      {diff.summary && <p className="mt-1 text-muted">{diff.summary}</p>}
    </div>
  );
}
