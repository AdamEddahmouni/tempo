/** Checks that quotes really occur in their source and marks them there. */
import type { Event, EvidenceRef } from '../api/contracts.gen';

export type Range = [start: number, end: number];

/** Finds a quote in a text, treating any run of whitespace as equal. Returns original offsets. */
export function locate(quote: string, text: string): Range | null {
  const words = quote.trim().split(/\s+/);
  if (!words[0]) return null;
  const pattern = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s+');
  const match = new RegExp(pattern).exec(text);
  return match ? [match.index, match.index + match[0].length] : null;
}

export function quoteIsVerified(ref: EvidenceRef, events: Event[]): boolean {
  const event = events.find((e) => e.id === ref.event_id);
  return !!event && locate(ref.quote, event.raw_text) !== null;
}

/** Splits text into marked and unmarked runs; overlapping quotes merge. */
export function markQuotes(text: string, quotes: string[]) {
  const ranges = quotes
    .map((q) => locate(q, text))
    .filter((r): r is Range => r !== null)
    .sort((a, b) => a[0] - b[0]);
  const merged: Range[] = [];
  for (const [start, end] of ranges) {
    const last = merged.at(-1);
    if (last && start <= last[1]) last[1] = Math.max(last[1], end);
    else merged.push([start, end]);
  }
  const parts: { text: string; marked: boolean }[] = [];
  let at = 0;
  for (const [start, end] of merged) {
    if (start > at) parts.push({ text: text.slice(at, start), marked: false });
    parts.push({ text: text.slice(start, end), marked: true });
    at = end;
  }
  if (at < text.length) parts.push({ text: text.slice(at), marked: false });
  return parts;
}

export function uniqueRefs(refs: EvidenceRef[]): EvidenceRef[] {
  const seen = new Map(refs.map((r) => [`${r.event_id}|${r.quote}`, r]));
  return [...seen.values()];
}
