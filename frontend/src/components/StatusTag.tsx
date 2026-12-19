/** Every status is a shape and a word, never colour alone. */
import { Ban, Check, CircleQuestionMark, Info, Sparkles, TriangleAlert, type LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import type { ClaimStatus } from '../api/contracts.gen';

export type Tone =
  | 'plain'
  | 'pass'
  | 'warn'
  | 'block'
  | 'info'
  | 'accent'
  | 'brand'
  | 'creator'
  | ClaimStatus;

const icons: Partial<Record<Tone, LucideIcon>> = {
  pass: Check,
  warn: TriangleAlert,
  block: Ban,
  info: Info,
  accent: Sparkles,
  unknown: CircleQuestionMark,
};

const claimWords: Record<ClaimStatus, string> = {
  verified: 'Verified',
  inferred: 'Inferred',
  conflicting: 'Conflicting',
  unknown: 'Unknown',
};

export function StatusTag({ tone = 'plain', children }: { tone?: Tone; children: ReactNode }) {
  const Icon = icons[tone];
  return (
    <span className={`tag ${tone === 'plain' ? '' : `tag-${tone}`}`}>
      {Icon && <Icon aria-hidden="true" />}
      {children}
    </span>
  );
}

export const ClaimTag = ({ status }: { status: ClaimStatus }) => (
  <StatusTag tone={status}>{claimWords[status]}</StatusTag>
);
