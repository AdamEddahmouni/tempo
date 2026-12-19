/** Loading, empty and error states, in the shape of the content they replace. */
import { AlertOctagon, Inbox, RotateCcw } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import type { SourceError } from '../api/source';

export function Loading({ what, rows = 3 }: { what: string; rows?: number }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 1200);
    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="space-y-4" role="status">
      <span className="sr-only">Loading {what}</span>
      {slow && <p className="text-meta text-muted">Still loading {what}.</p>}
      <div className="space-y-2.5">
        <div className="skeleton h-4 w-32" aria-hidden="true" />
        <div className="skeleton h-9 w-2/3 max-w-xl" aria-hidden="true" />
      </div>
      <div className="space-y-3 pt-2">
        {Array.from({ length: rows }, (_, i) => (
          <div key={i} className="sheet p-4" aria-hidden="true">
            <div className="flex items-center justify-between gap-4">
              <div className="skeleton h-5 w-1/3" />
              <div className="skeleton h-5 w-20" />
            </div>
            <div className="skeleton mt-3 h-4 w-3/4" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function Failure({ error, what, retry }: { error: SourceError; what: string; retry(): void }) {
  return (
    <div
      role="alert"
      className="sheet max-w-2xl border-block-border border-l-4 border-l-block-solid bg-block-bg/40 p-6"
    >
      <div className="flex items-start gap-3">
        <AlertOctagon className="mt-0.5 size-5 shrink-0 text-block" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h2>Could not load {what}</h2>
          <p className="mt-2 text-ink">{error.message}</p>
          <p className="mt-1 text-meta text-muted">Nothing was sent or changed.</p>
          <button type="button" className="btn mt-4" onClick={retry}>
            <RotateCcw className="size-4" aria-hidden="true" /> Try again
          </button>
        </div>
      </div>
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="sheet flex flex-col items-start gap-3 p-7">
      <div className="inline-flex size-10 items-center justify-center rounded-lg border border-line bg-sunk text-accent-soft">
        <Inbox className="size-5" aria-hidden="true" />
      </div>
      <div>
        <h2>{title}</h2>
        {children && <div className="mt-2 text-muted">{children}</div>}
      </div>
    </div>
  );
}
