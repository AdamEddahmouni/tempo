/**
 * Where each side stands on each term, from structured fields only. Free text is never
 * parsed for numbers. A side with no profile entry and no quoted evidence is unknown.
 */
import type { Claim, Creator, Deal, Event, EvidenceRef, PartyRole } from '../api/contracts.gen';
import { money } from './format';
import { uniqueRefs } from './evidence';

export type Basis = 'quote' | 'profile' | 'unknown';

export interface Position {
  party: 'brand' | 'creator';
  label: string;
  /** Present only for terms measured on a scale. */
  value: number | null;
  basis: Basis;
  evidence: EvidenceRef[];
}

export type TermStatus = 'apart' | 'within' | 'needs_answer' | 'unknown';

export interface Term {
  id: 'usage' | 'exclusivity' | 'fee';
  name: string;
  kind: 'choice' | 'scale';
  brand: Position;
  creator: Position;
  status: TermStatus;
  statusLabel: string;
  /** Text alternative for the graphic. */
  summary: string;
  /** What this comparison covers, when that is narrower than its name suggests. */
  scope?: string;
  /** Fixed axis, so markers move rather than rescale when facts change. */
  domain?: [number, number];
  unit?: 'days' | 'cents';
}

interface Input {
  deal: Deal;
  creator: Creator;
  claims: Claim[];
  events: Event[];
}

const unknown = (party: Position['party'], label: string, evidence: EvidenceRef[] = []): Position => ({
  party,
  label,
  value: null,
  basis: 'unknown',
  evidence,
});

export function termPositions({ deal, creator, claims, events }: Input): Term[] {
  const actorOf = new Map(events.map((e) => [e.id, e.actor]));
  /**
   * The current claim a party stands behind for this term. W1 keeps superseded claims (valid_to
   * set) and records a side's refusal of the other's term as its own claim, so the first match is
   * not reliable: a retired budget, or the creator's "rejected" copy of the brand's ask, would be
   * drawn as a live position. Only claims still in force, asserted first-hand, are used; the
   * named party's claim wins, then any party's.
   */
  const notAPosition = new Set(['rejected', 'retracted', 'hearsay_relay']);
  const claim = (subject: string, predicate: string, party?: PartyRole) => {
    const live = claims.filter(
      (c) =>
        c.subject === subject &&
        c.predicate === predicate &&
        !c.valid_to &&
        !notAPosition.has(c.modality ?? ''),
    );
    return (party ? live.find((c) => c.party === party) : undefined) ?? live[0];
  };

  /** Quotes on these claims that one party actually said, oldest first. */
  const saidBy = (party: PartyRole, ...subjects: (Claim | undefined)[]) =>
    uniqueRefs(
      subjects
        .flatMap((c) => c?.evidence ?? [])
        .filter((ref) => actorOf.get(ref.event_id) === party),
    ).sort((a, b) => a.event_id.localeCompare(b.event_id));

  /** A claim tagged with a party counts for that party even without a quote. */
  const assertedBy = (party: PartyRole, c: Claim | undefined) => c?.party === party;

  const prefs = creator.stated_preferences ?? {};
  const name = creator.name.split(' ')[0];
  const terms: Term[] = [];

  const usage = deal.terms?.usage_rights;
  if (usage) {
    const perpetual = claim('usage_rights', 'perpetual', 'brand');
    const paid = claim('usage_rights', 'compensation_cents', 'brand');
    const brandRefs = saidBy('brand', perpetual, paid);
    const creatorRefs = saidBy('creator', perpetual, paid);
    const requiresPay = prefs.requires_paid_media_compensation === true;
    const brandKnown = brandRefs.length > 0 || assertedBy('brand', perpetual);
    const duration = usage.perpetual ? 'Perpetual' : (usage.term_description ?? 'Length unstated');
    const pay = usage.compensation_cents;
    const brand: Position = brandKnown
      ? {
          party: 'brand',
          value: null,
          basis: 'quote',
          evidence: brandRefs,
          label:
            pay === 0
              ? `${duration}, no extra fee`
              : typeof pay === 'number'
                ? `${duration}, ${money(pay)} usage fee`
                : `${duration}, fee not itemised`,
        }
      : unknown('brand', 'Not stated');

    let status: TermStatus = 'unknown';
    let creatorSide: Position = unknown('creator', 'Not stated', creatorRefs);
    if (requiresPay && brandKnown && usage.perpetual && pay === 0) {
      status = 'apart';
      creatorSide = {
        party: 'creator',
        value: null,
        basis: creatorRefs.length ? 'quote' : 'profile',
        evidence: creatorRefs,
        label: 'Paid-media use must be paid',
      };
    } else if (brandKnown && usage.perpetual && pay == null) {
      status = 'needs_answer';
      creatorSide = unknown('creator', 'Has not answered this', creatorRefs);
    } else if (requiresPay) {
      creatorSide = {
        party: 'creator',
        value: null,
        basis: 'profile',
        evidence: creatorRefs,
        label: 'Paid-media use must be paid',
      };
      if (typeof pay === 'number' && pay > 0 && !usage.perpetual) status = 'within';
    }
    terms.push({
      id: 'usage',
      name: 'Usage rights',
      kind: 'choice',
      brand,
      creator: creatorSide,
      status,
      statusLabel: {
        apart: 'No overlap',
        within: 'Within terms',
        needs_answer: `Needs ${name}`,
        unknown: 'Unknown',
      }[status],
      summary: `Usage rights. Brand: ${brand.label}. ${name}: ${creatorSide.label}.`,
    });
  }

  const exclusivity = deal.terms?.exclusivity;
  if (exclusivity) {
    const days = claim('exclusivity', 'duration_days', 'brand');
    const brandRefs = saidBy('brand', days);
    const asked = exclusivity.duration_days;
    const max = typeof prefs.max_exclusivity_days === 'number' ? prefs.max_exclusivity_days : null;
    const brand: Position =
      typeof asked === 'number' && (brandRefs.length > 0 || assertedBy('brand', days))
        ? { party: 'brand', value: asked, basis: 'quote', evidence: brandRefs, label: `Asks ${asked} days` }
        : unknown('brand', 'Not stated');
    const creatorSide: Position =
      max === null
        ? unknown('creator', 'No maximum on file')
        : {
            party: 'creator',
            value: max,
            basis: 'profile',
            evidence: saidBy('creator', days),
            label: `Maximum ${max} days`,
          };
    const comparable = brand.value !== null && creatorSide.value !== null;
    const status: TermStatus = !comparable ? 'unknown' : brand.value! > creatorSide.value! ? 'apart' : 'within';
    terms.push({
      id: 'exclusivity',
      name: 'Exclusivity',
      kind: 'scale',
      unit: 'days',
      domain: [0, Math.max(120, Math.ceil((brand.value ?? 0) / 30) * 30)],
      brand,
      creator: creatorSide,
      status,
      statusLabel:
        status === 'apart'
          ? `${brand.value! - creatorSide.value!} days apart`
          : status === 'within'
            ? 'Within maximum'
            : 'Unknown',
      summary: `Exclusivity. Brand: ${brand.label}. ${name}: ${creatorSide.label}.`,
    });
  }

  const budget = claim('budget', 'cents', 'brand');
  const offer = typeof budget?.value === 'number' ? budget.value : null;
  const floor = creator.rate_floor_cents ?? null;
  if (offer !== null || floor !== null) {
    const brand: Position =
      offer === null
        ? unknown('brand', 'No offer on record')
        : {
            party: 'brand',
            value: offer,
            basis: 'quote',
            evidence: saidBy('brand', budget),
            label: `Offers ${money(offer)}`,
          };
    const creatorSide: Position =
      floor === null
        ? unknown('creator', 'No rate floor on file')
        : { party: 'creator', value: floor, basis: 'profile', evidence: [], label: `Floor ${money(floor)}` };
    const status: TermStatus =
      offer === null || floor === null ? 'unknown' : offer >= floor ? 'within' : 'apart';
    const anchor = floor ?? offer!;
    terms.push({
      id: 'fee',
      name: 'Offer vs rate floor',
      kind: 'scale',
      unit: 'cents',
      domain: [Math.round(anchor * 0.6), Math.max(Math.round(anchor * 1.8), Math.round((offer ?? 0) * 1.1))],
      brand,
      creator: creatorSide,
      status,
      statusLabel:
        status === 'within' ? 'Above floor' : status === 'apart' ? 'Below floor' : 'Unknown',
      summary: `Offer against the creator's profile rate floor. Brand: ${brand.label}. ${name}: ${creatorSide.label}.`,
      scope:
        'Compares the brand offer with the profile rate floor only. Usage rights and exclusivity are priced on top, so the package can still fall short; see Viability.',
    });
  }

  return terms;
}
