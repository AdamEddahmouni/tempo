/** Marks a sample statement the record does not support. Live data carries no such list. */
import { useDesk } from '../app/store';
import { StatusTag } from './StatusTag';

export function CaveatNotes({ text }: { text: string }) {
  const { source } = useDesk();
  return (
    <>
      {(source.demo?.caveats ?? [])
        .filter((c) => text.includes(c.match))
        .map((c) => (
          <p
            key={c.match}
            className="mt-2 flex items-start gap-2 rounded-md border border-warn-border/60 bg-warn-bg/45 px-2.5 py-1.5 text-meta text-ink"
          >
            <StatusTag tone="warn">Unsupported</StatusTag>
            <span>{c.note}</span>
          </p>
        ))}
    </>
  );
}
