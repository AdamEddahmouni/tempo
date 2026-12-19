/** Tempo navigation bar: brand mark, four workspaces, connection mode, and demo controls. */
import { Database, Play, Radio, RotateCcw } from 'lucide-react';
import { useState } from 'react';
import { brand } from '../brand';
import { Dialog } from '../components/Dialog';
import { TempoMark } from '../components/TempoMark';
import { paths, type Route } from './router';
import { useDesk } from './store';

export function Header({ route }: { route: Route }) {
  const { source, currentDeal: target, replied, demoBusy, demoError, playReply, resetDemo } = useDesk();
  const [notes, setNotes] = useState(false);
  const { demo } = source;

  const links = [
    { label: 'Operations', href: paths.operations, current: route.page === 'operations' },
    ...(target
      ? [
          { label: 'Deal', href: paths.deal(target), current: route.page === 'deal' },
          { label: 'Decision', href: paths.decision(target), current: route.page === 'decision' },
        ]
      : []),
    { label: 'Intelligence Lab', href: paths.lab, current: route.page === 'lab' },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-ground/90 backdrop-blur-md">
      {/* Restrained Tempo violet signature hairline */}
      <div
        aria-hidden="true"
        className="h-[2px] w-full bg-gradient-to-r from-transparent via-accent-soft/65 to-transparent"
      />
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 py-2.5">
          {/* Brand lockup */}
          <a
            href={paths.operations}
            className="group flex items-center gap-2.5 py-1 text-ink no-underline"
          >
            <TempoMark size={28} />
            <span className="flex items-baseline gap-2.5">
              <span className="text-[1.125rem] font-bold tracking-[-0.025em] text-ink">
                {brand.name}
              </span>
              <span
                aria-hidden="true"
                className="hidden h-3.5 w-px self-center bg-line-strong/70 lg:inline-block"
              />
              <span className="hidden text-meta text-muted lg:inline">
                {brand.tagline}
              </span>
            </span>
          </a>

          {/* Connection status or demo controls — stays on Row 1 on mobile */}
          <div className="ml-auto flex flex-wrap items-center gap-2 wide:order-3">
            {demo ? (
              <>
                <button type="button" className="btn btn-quiet btn-small" onClick={() => setNotes(true)}>
                  <Database className="size-3.5 text-accent-soft" aria-hidden="true" />
                  <span>Demo data</span>
                </button>
                <button
                  type="button"
                  className="btn btn-quiet btn-small"
                  onClick={() => playReply(demo.dealId)}
                  disabled={replied || demoBusy}
                >
                  <Play className="size-3.5 text-accent-soft" aria-hidden="true" />
                  <span>{replied ? 'Reply added' : 'Play brand reply'}</span>
                </button>
                <button type="button" className="btn btn-quiet btn-small" onClick={resetDemo}>
                  <RotateCcw className="size-3.5" aria-hidden="true" />
                  <span>Reset</span>
                </button>
                <a href="?source=http" className="link text-meta">
                  Switch to Live API
                </a>
              </>
            ) : (
              <span className="inline-flex min-h-8 items-center gap-2 rounded-full border border-pass-border bg-pass-bg/75 px-3 text-meta font-medium text-pass">
                <span className="relative flex size-2" aria-hidden="true">
                  <span className="absolute inline-flex size-full rounded-full bg-pass-solid opacity-75" />
                  <span className="relative inline-flex size-2 rounded-full bg-pass" />
                </span>
                <Radio className="size-3.5" aria-hidden="true" />
                Live API
              </span>
            )}
          </div>

          {/* Primary workspace navigation — clean inline on desktop, dedicated sleek row on mobile */}
          <nav
            aria-label="Workspaces"
            className="order-3 w-full border-t border-line/70 pt-2 wide:order-2 wide:w-auto wide:border-t-0 wide:pt-0"
          >
            <ul className="m-0 flex list-none flex-wrap items-center gap-1 p-0">
              {links.map((link) => (
                <li key={link.label}>
                  <a
                    href={link.href}
                    aria-current={link.current ? 'page' : undefined}
                    className={`relative inline-flex min-h-9 items-center rounded-lg px-3 text-meta font-medium whitespace-nowrap no-underline transition-colors ${
                      link.current
                        ? 'bg-accent-bg text-accent-bright shadow-[inset_0_0_0_1px_var(--color-accent-border)]'
                        : 'text-muted hover:bg-elevated/70 hover:text-ink'
                    }`}
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </div>

      {demoError && (
        <div className="border-t border-block-border bg-block-bg/80">
          <p role="alert" className="mx-auto max-w-[82rem] px-4 py-2 text-meta text-block sm:px-6 lg:px-8">
            {demoError}
          </p>
        </div>
      )}

      {notes && demo && (
        <Dialog title="About the demo data" onClose={() => setNotes(false)}>
          <p className="mt-2 text-muted">
            Everything here is synthetic and no message is ever sent. These are its known gaps:
          </p>
          <ul className="m-0 mt-4 list-none space-y-3 p-0">
            {demo.dataNotes.map((note) => (
              <li key={note.title} className="sheet-sunk p-3.5">
                <p className="font-semibold text-ink">{note.title}</p>
                <p className="mt-1 text-meta text-muted">{note.detail}</p>
              </li>
            ))}
          </ul>
          <div className="mt-5 flex justify-end">
            <button type="button" className="btn" onClick={() => setNotes(false)}>
              Close
            </button>
          </div>
        </Dialog>
      )}
    </header>
  );
}
