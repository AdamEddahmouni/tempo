/**
 * Derives the commercial viability picture from Tempo's reconstructed context.
 *
 * Rules that shape every number below:
 *
 * 1. Only live, first-hand claims count: nothing superseded (`valid_to`), rejected,
 *    retracted or relayed as hearsay becomes a party's current position.
 * 2. A party owns only the facts it has authority over. A creator quoting a brand
 *    figure is not the brand's offer; a brand does not set the creator's floor.
 * 3. An all-in total and its components are alternatives for counting. If the
 *    record says "$6,100 total = $4,000 base + $2,100 rights", the minimum is
 *    $6,100 - never $12,200.
 * 4. Mutually exclusive quotes are never summed. Two usage prices in one
 *    conversation are a menu, not add-ons.
 * 5. A manager's ask is a negotiating target, not a mandatory creator floor.
 * 6. A profile rate is a fallback. A deal-specific statement from the creator or
 *    their manager supersedes it; a brand statement never does.
 * 7. Clearing a threshold is not permission and not consent. The assessment
 *    never reports creator consent as established.
 */
import type { Claim, PartyRole } from '../../api/contracts.gen';
import { uniqueRefs } from '../../lib/evidence';
import {
  addCents,
  isCents,
  maxCents,
  minCents,
  readCents,
  singleDecomposition,
  uniqueCents,
  type AmountRef,
} from './commercialMath';
import type {
  Assumption,
  CarveOut,
  ExclusivityComparison,
  FactBasis,
  FactConfidence,
  MissingInformation,
  MoneyFact,
  RequirementOption,
  RightsGroup,
  RightsOption,
  SourceClaim,
  ViabilityAssessment,
  ViabilityContext,
  ViabilityStatus,
} from './types';

const NOT_A_POSITION = new Set(['rejected', 'retracted', 'hearsay_relay']);
const isTalent = (party: PartyRole | null): boolean => party === 'creator' || party === 'manager';

const RELEVANT_SUBJECTS = new Set([
  'budget',
  'compensation',
  'usage_rights',
  'exclusivity',
  'creator_profile',
  'creator_preference',
]);

const FLOOR = 'compensation.floor_cents';
const ASK = 'compensation.ask_cents';
const USAGE_FEE = 'usage_rights.fee_ask_cents';
const USAGE_COMP = 'usage_rights.compensation_cents';
const PROFILE_FLOOR = 'creator_profile.rate_floor_cents';
const PROFILE_UPLIFT = 'creator_preference.perpetual_uplift_cents';

const isLive = (claim: Claim) => !claim.valid_to && !NOT_A_POSITION.has(claim.modality ?? '');

const keyOf = (claim: Claim) => `${claim.subject}.${claim.predicate}`;

const valueText = (value: unknown): string => {
  if (value === null || value === undefined) return 'null';
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return String(value);
  }
  const text = JSON.stringify(value);
  return text.length > 80 ? `${text.slice(0, 77)}...` : text;
};

const formatAmount = (cents: number, currency: string): string => {
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      maximumFractionDigits: cents % 100 === 0 ? 0 : 2,
    }).format(cents / 100);
  } catch {
    return `${currency} ${(cents / 100).toFixed(2)}`;
  }
};

interface Indexed {
  claim: Claim;
  party: PartyRole | null;
  key: string;
  cents: number | null;
}

interface TalentAmount extends Indexed {
  kind: 'floor' | 'ask' | 'usage-fee';
  cents: number;
}

const groupBy = <T, K>(items: readonly T[], key: (item: T) => K): Map<K, T[]> => {
  const out = new Map<K, T[]>();
  for (const item of items) {
    const k = key(item);
    const list = out.get(k);
    if (list) list.push(item);
    else out.set(k, [item]);
  }
  return out;
};

const uniqueStrings = (values: readonly (string | null | undefined)[]): string[] => [
  ...new Set(values.filter((v): v is string => typeof v === 'string' && v.trim().length > 0)),
];

const basisFor = (party: PartyRole | null): FactBasis =>
  party === 'brand'
    ? 'brand-stated'
    : party === 'creator'
      ? 'creator-stated'
      : party === 'manager'
        ? 'manager-stated'
        : 'unknown';

export function deriveViability(context: ViabilityContext): ViabilityAssessment {
  const detail = context.detail;
  const events = context.events ?? [];
  const eventsById = new Map(events.map((event) => [event.id, event]));
  const claims = detail.state.claims ?? [];
  const currency = (detail.deal.currency ?? 'USD').trim().toUpperCase() || 'USD';
  const missing: MissingInformation[] = [];
  const assumptions: Assumption[] = [];
  const marks = new Map<string, { used: boolean; reason: string }>();

  const mark = (claim: Claim, used: boolean, reason: string) => {
    const previous = marks.get(claim.id);
    if (!previous || (!previous.used && used)) marks.set(claim.id, { used, reason });
  };

  const partyOf = (claim: Claim): PartyRole | null => {
    if (claim.party) return claim.party;
    const actors = new Set(
      (claim.evidence ?? [])
        .map((ref) => eventsById.get(ref.event_id)?.actor)
        .filter((actor): actor is PartyRole => Boolean(actor)),
    );
    return actors.size === 1 ? [...actors][0] : null;
  };

  const indexed: Indexed[] = claims.map((claim) => ({
    claim,
    party: partyOf(claim),
    key: keyOf(claim),
    cents: readCents(claim.value),
  }));

  const fact = (
    cents: number,
    label: string,
    basis: FactBasis,
    confidence: FactConfidence,
    sourceClaims: readonly Claim[],
    caveat?: string,
  ): MoneyFact => ({
    cents,
    currency,
    label,
    basis,
    confidence,
    claimIds: [...new Set(sourceClaims.map((c) => c.id))],
    evidence: uniqueRefs(sourceClaims.flatMap((c) => c.evidence ?? [])),
    caveat,
  });

  const amountRefs = (items: readonly Indexed[]): AmountRef<Indexed>[] =>
    items
      .filter((item): item is Indexed & { cents: number } => isCents(item.cents))
      .map((item) => ({ value: item.cents, ref: item }));

  // ---------------------------------------------------------------------
  // Brand offer and ceiling
  // ---------------------------------------------------------------------
  const brandBudget = indexed.filter(
    (item) => item.key === 'budget.cents' && item.party === 'brand',
  );
  let brandOffer: MoneyFact | null = null;
  const liveBrandBudget = brandBudget.filter((item) => isLive(item.claim));
  for (const item of liveBrandBudget) {
    if (!isCents(item.cents)) {
      missing.push({
        code: 'brand-offer-invalid',
        message: `A brand budget claim is not a valid non-negative amount in cents (claim ${item.claim.id}).`,
      });
      mark(item.claim, false, 'Invalid monetary value');
    }
  }
  const budgetGroups = groupBy(
    liveBrandBudget.filter((item): item is Indexed & { cents: number } => isCents(item.cents)),
    (item) => item.cents,
  );
  if (budgetGroups.size === 1) {
    const [cents, items] = [...budgetGroups.entries()][0];
    brandOffer = fact(
      cents,
      'Brand offer',
      'brand-stated',
      'evidenced',
      items.map((item) => item.claim),
    );
    items.forEach((item) => mark(item.claim, true, 'Live brand offer'));
  } else if (budgetGroups.size > 1) {
    const agreed = [...budgetGroups.entries()].filter(([, items]) =>
      items.some((item) => item.claim.modality === 'agreed'),
    );
    const values = [...budgetGroups.keys()].map((cents) => formatAmount(cents, currency)).join(', ');
    if (agreed.length === 1) {
      const [cents, items] = agreed[0];
      brandOffer = fact(
        cents,
        'Brand offer',
        'agreed',
        'evidenced',
        items.map((item) => item.claim),
        `Other active brand figures exist (${values}) but are not the agreed position.`,
      );
      items.forEach((item) => mark(item.claim, true, 'Agreed brand position'));
      for (const [, others] of budgetGroups) {
        if (others === items) continue;
        others.forEach((item) => mark(item.claim, false, 'Lower-authority brand figure, not the agreed position'));
      }
    } else {
      missing.push({
        code: 'brand-offer-conflict',
        message: `Active brand figures disagree (${values}); no single offer is established.`,
      });
      for (const [, items] of budgetGroups) {
        items.forEach((item) => mark(item.claim, false, 'Conflicting brand figure'));
      }
    }
  } else {
    missing.push({ code: 'brand-offer-missing', message: 'No live brand offer amount is on record.' });
  }

  let brandCeiling: MoneyFact | null = null;
  const ceilingClaims = indexed.filter(
    (item) => item.key === 'budget.hard_ceiling_cents' && item.party === 'brand' && isLive(item.claim),
  );
  const ceilingValues = uniqueCents(ceilingClaims.map((item) => item.cents));
  if (ceilingValues.length === 1) {
    const cents = ceilingValues[0];
    brandCeiling = fact(
      cents,
      'Brand hard ceiling',
      'brand-stated',
      'evidenced',
      ceilingClaims.filter((item) => item.cents === cents).map((item) => item.claim),
    );
    ceilingClaims.forEach((item) => mark(item.claim, true, 'Brand ceiling'));
    if (brandOffer && brandOffer.cents > cents) {
      missing.push({
        code: 'brand-ceiling-below-offer',
        message: `The live brand offer (${formatAmount(brandOffer.cents, currency)}) exceeds the active hard ceiling (${formatAmount(cents, currency)}); one of them is out of date.`,
      });
    }
  } else if (ceilingValues.length > 1) {
    missing.push({
      code: 'brand-ceiling-conflict',
      message: `Active brand ceilings disagree (${ceilingValues
        .map((cents) => formatAmount(cents, currency))
        .join(', ')}).`,
    });
    ceilingClaims.forEach((item) => mark(item.claim, false, 'Conflicting brand ceiling'));
  }

  // ---------------------------------------------------------------------
  // Talent money: floors, asks and rights prices
  // ---------------------------------------------------------------------
  const talentMoney: TalentAmount[] = [];
  for (const item of indexed) {
    if (!isTalent(item.party) || !isLive(item.claim)) continue;
    const kind =
      item.key === FLOOR ? 'floor' : item.key === ASK ? 'ask' : item.key === USAGE_FEE ? 'usage-fee' : null;
    if (!kind) continue;
    if (!isCents(item.cents)) {
      missing.push({
        code: 'talent-amount-invalid',
        message: `A talent-side amount is not a valid non-negative amount in cents (claim ${item.claim.id}).`,
      });
      mark(item.claim, false, 'Invalid monetary value');
      continue;
    }
    talentMoney.push({ ...item, kind, cents: item.cents });
  }

  const floorClaims = talentMoney.filter((item) => item.kind === 'floor');
  const askClaims = talentMoney.filter((item) => item.kind === 'ask');
  const feeClaims = talentMoney.filter((item) => item.kind === 'usage-fee');

  const profileFloorItem = indexed.find(
    (item) => item.key === PROFILE_FLOOR && isLive(item.claim) && isCents(item.cents),
  );
  const profileUpliftItem = indexed.find(
    (item) => item.key === PROFILE_UPLIFT && isLive(item.claim) && isCents(item.cents),
  );
  const profileFloorCents =
    profileFloorItem?.cents ?? readCents(detail.creator.rate_floor_cents);
  const profileUpliftCents =
    profileUpliftItem?.cents ??
    readCents(detail.creator.stated_preferences?.perpetual_uplift_cents);
  const profileFloorClaims = profileFloorItem ? [profileFloorItem.claim] : [];

  // ---------------------------------------------------------------------
  // What rights is the brand requesting?
  // ---------------------------------------------------------------------
  const requestedFlag = (predicate: string): boolean | null => {
    const items = indexed.filter(
      (item) =>
        item.key === `usage_rights.${predicate}` &&
        item.party === 'brand' &&
        isLive(item.claim) &&
        typeof item.claim.value === 'boolean',
    );
    const values = [...new Set(items.map((item) => item.claim.value as boolean))];
    if (values.length === 1) {
      items.forEach((item) => mark(item.claim, true, 'Requested right'));
      return values[0];
    }
    if (values.length > 1) {
      missing.push({
        code: 'usage-request-conflict',
        message: `The brand's usage request for ${predicate.replaceAll('_', ' ')} is contradictory.`,
      });
      items.forEach((item) => mark(item.claim, false, 'Contradictory brand request'));
    }
    return null;
  };

  const requestedDaysItems = indexed.filter(
    (item) =>
      item.key === 'usage_rights.duration_days' &&
      item.party === 'brand' &&
      isLive(item.claim) &&
      isCents(item.cents),
  );
  const requestedDayValues = uniqueCents(requestedDaysItems.map((item) => item.cents));
  let requestedUsageDays: number | null = null;
  if (requestedDayValues.length === 1) {
    requestedUsageDays = requestedDayValues[0];
    requestedDaysItems.forEach((item) => mark(item.claim, true, 'Requested usage term'));
  } else if (requestedDayValues.length > 1) {
    missing.push({
      code: 'usage-term-conflict',
      message: `The brand's requested usage term is contradictory (${requestedDayValues.join(', ')} days).`,
    });
    requestedDaysItems.forEach((item) => mark(item.claim, false, 'Contradictory usage term'));
  }

  const perpetualFlag = requestedFlag('perpetual');
  const paidMediaFlag = requestedFlag('paid_media');
  const perpetualRequested = perpetualFlag ?? detail.deal.terms?.usage_rights?.perpetual === true;
  const paidMediaRequested =
    paidMediaFlag ?? detail.deal.terms?.usage_rights?.paid_media_allowed === true;
  const usageRequested = perpetualRequested || paidMediaRequested || requestedUsageDays !== null;

  // ---------------------------------------------------------------------
  // Rights price options (never summed)
  // ---------------------------------------------------------------------
  const durationByEvent = new Map<string, number[]>();
  for (const item of indexed) {
    if (item.key !== 'usage_rights.duration_days' || !isLive(item.claim) || !isCents(item.cents)) continue;
    const eventId = item.claim.evidence?.[0]?.event_id;
    if (!eventId) continue;
    const list = durationByEvent.get(eventId) ?? [];
    list.push(item.cents);
    durationByEvent.set(eventId, list);
  }

  const rawOptions: RightsOption[] = feeClaims.map((item) => {
    const eventId = item.claim.evidence?.[0]?.event_id ?? null;
    const eventDays = eventId ? uniqueCents(durationByEvent.get(eventId) ?? []) : [];
    const termDays = eventDays.length === 1 ? eventDays[0] : null;
    const covers: string[] = [];
    if (perpetualRequested) covers.push('perpetual');
    if (paidMediaRequested) covers.push('paid media');
    if (requestedUsageDays !== null) covers.push(`${requestedUsageDays}-day term`);
    const applicable: RightsOption['applicable'] =
      requestedUsageDays !== null && termDays !== null
        ? termDays >= requestedUsageDays
          ? 'yes'
          : 'no'
        : feeClaims.length === 1
          ? 'yes'
          : 'unknown';
    return {
      id: `rights:${item.claim.id}`,
      label: covers.length ? covers.join(' + ') : 'Usage rights',
      cents: item.cents,
      termDays,
      applicable,
      basis: basisFor(item.party),
      claimIds: [item.claim.id],
      evidence: uniqueRefs(item.claim.evidence ?? []),
      caveat:
        applicable === 'yes' && termDays === null
          ? 'The record does not itemise which right this price covers.'
          : applicable === 'unknown'
            ? 'It is not established which term or right this price covers.'
            : undefined,
    };
  });

  if (perpetualRequested && rawOptions.length === 0 && isCents(profileUpliftCents)) {
    rawOptions.push({
      id: 'rights:profile-uplift',
      label: 'Perpetual usage (profile rate)',
      cents: profileUpliftCents,
      termDays: null,
      applicable: 'yes',
      basis: 'profile',
      claimIds: profileUpliftItem ? [profileUpliftItem.claim.id] : [],
      evidence: uniqueRefs(profileUpliftItem?.claim.evidence ?? []),
      caveat: 'From the creator profile. A deal-specific quote would supersede it.',
    });
    if (profileUpliftItem) mark(profileUpliftItem.claim, true, 'Perpetual rights price from profile');
  } else if (profileUpliftItem && feeClaims.length > 0) {
    mark(profileUpliftItem.claim, false, 'Deal-specific rights quote supersedes the profile rate');
  }

  // A term the creator is open to, with no price in the structured record, is
  // still an alternative: show it as unpriced rather than dropping it or
  // borrowing a neighbouring price.
  const pricedEvents = new Set(
    rawOptions.flatMap((option) => option.evidence.map((reference) => reference.event_id)),
  );
  for (const item of indexed) {
    if (
      item.key !== 'usage_rights.duration_days' ||
      !isTalent(item.party) ||
      !isLive(item.claim) ||
      !isCents(item.cents)
    ) {
      continue;
    }
    const eventId = item.claim.evidence?.[0]?.event_id;
    if (!eventId || pricedEvents.has(eventId)) continue;
    rawOptions.push({
      id: `rights:duration:${item.claim.id}`,
      label: 'Usage term option',
      cents: null,
      termDays: item.cents,
      applicable:
        requestedUsageDays !== null
          ? item.cents >= requestedUsageDays
            ? 'yes'
            : 'no'
          : 'unknown',
      basis: basisFor(item.party),
      claimIds: [item.claim.id],
      evidence: uniqueRefs(item.claim.evidence ?? []),
      caveat: 'A duration option with no price in the structured record.',
    });
    mark(item.claim, true, 'Usage term alternative (unpriced)');
  }

  // Merge identical amounts/terms: the same menu item quoted twice is one option.
  const mergedOptions = new Map<string, RightsOption>();
  for (const option of rawOptions) {
    const key = `${option.cents ?? 'none'}|${option.termDays ?? 'none'}|${option.applicable}`;
    const previous = mergedOptions.get(key);
    if (previous) {
      mergedOptions.set(key, {
        ...previous,
        claimIds: [...new Set([...previous.claimIds, ...option.claimIds])],
        evidence: uniqueRefs([...previous.evidence, ...option.evidence]),
      });
    } else {
      mergedOptions.set(key, option);
    }
  }
  const rightsOptions = [...mergedOptions.values()];

  const rights: RightsGroup[] = rightsOptions.length
    ? [
        {
          id: 'usage-prices',
          label: 'Usage rights prices',
          options: rightsOptions,
          reason:
            'Quoted together or against the same rights, these are alternatives. The record does not establish that they cover different rights, so they are never added.',
        },
      ]
    : [];

  if (
    feeClaims.length > 0 &&
    perpetualFlag === null &&
    paidMediaFlag === null &&
    requestedUsageDays === null &&
    detail.deal.terms?.usage_rights == null
  ) {
    assumptions.push({
      code: 'rights-price-without-request',
      message:
        'The creator side priced usage, but no brand usage request is recorded; the price is still shown as the applicable rights line.',
    });
  }

  const applicableValues = uniqueCents(
    rightsOptions.filter((option) => option.applicable === 'yes').map((option) => option.cents),
  );
  const uncertainValues = uniqueCents(
    rightsOptions.filter((option) => option.applicable === 'unknown').map((option) => option.cents),
  );

  const exclusivityRequestedDaysRaw =
    detail.deal.terms?.exclusivity?.duration_days ?? null;
  const exclusivityRequested =
    (isCents(exclusivityRequestedDaysRaw) && exclusivityRequestedDaysRaw > 0) ||
    indexed.some(
      (item) =>
        item.key === 'exclusivity.duration_days' &&
        item.party === 'brand' &&
        isLive(item.claim) &&
        isCents(item.cents) &&
        item.cents > 0,
    );

  let applicableRightsTotal: number | null = null;
  const anyRightsSignal =
    perpetualFlag !== null ||
    paidMediaFlag !== null ||
    requestedUsageDays !== null ||
    feeClaims.length > 0 ||
    rightsOptions.length > 0 ||
    exclusivityRequested ||
    detail.deal.terms?.usage_rights != null;
  if (!usageRequested && !exclusivityRequested && rightsOptions.length === 0) {
    // Zero is a claim about the package, not a default for an empty record.
    applicableRightsTotal = anyRightsSignal ? 0 : null;
    if (!anyRightsSignal) {
      assumptions.push({
        code: 'rights-not-recorded',
        message:
          'No usage-rights term or price is recorded, so the rights component is unknown rather than assumed to be zero.',
      });
    }
  } else if (applicableValues.length === 1 && uncertainValues.every((v) => v === applicableValues[0])) {
    applicableRightsTotal = applicableValues[0];
  } else if (applicableValues.length > 1) {
    missing.push({
      code: 'rights-price-ambiguous',
      message: `Several rights prices could apply (${applicableValues
        .map((cents) => formatAmount(cents, currency))
        .join(', ')}); they are shown separately and not summed.`,
    });
  } else if (usageRequested && rightsOptions.length === 0) {
    missing.push({
      code: 'rights-price-missing',
      message: 'The brand requests paid or extended usage rights, but no creator-side price is on record.',
    });
  } else if (usageRequested && applicableValues.length === 0) {
    missing.push({
      code: 'rights-price-not-applicable',
      message: 'Every recorded rights price is quoted for a different term than the brand requests.',
    });
  }

  if (exclusivityRequested) {
    const exclusivityPay = detail.deal.terms?.exclusivity?.compensation_cents;
    if (isCents(exclusivityPay) && exclusivityPay === 0) {
      missing.push({
        code: 'exclusivity-price-missing',
        message:
          'Exclusivity is requested; the brand proposal prices it at $0 and no creator-side exclusivity price is on record.',
      });
    }
  }

  // Brand's own rights valuation is not a creator price.
  let brandRightsCompensation: MoneyFact | null = null;
  const brandRightsClaims = indexed.filter(
    (item) => item.key === USAGE_COMP && item.party === 'brand' && isLive(item.claim),
  );
  const brandRightsValues = uniqueCents(brandRightsClaims.map((item) => item.cents));
  if (brandRightsValues.length === 1) {
    const cents = brandRightsValues[0];
    brandRightsCompensation = fact(
      cents,
      cents === 0 ? 'Brand prices rights at $0' : 'Brand rights compensation',
      'brand-stated',
      'stated',
      brandRightsClaims.filter((item) => item.cents === cents).map((item) => item.claim),
      'The brand’s valuation of the rights, not the creator’s price.',
    );
    brandRightsClaims.forEach((item) => mark(item.claim, true, 'Brand rights valuation'));
  } else if (brandRightsValues.length > 1) {
    missing.push({
      code: 'brand-rights-conflict',
      message: 'The brand states more than one rights compensation figure.',
    });
    brandRightsClaims.forEach((item) => mark(item.claim, false, 'Conflicting brand rights figure'));
  }

  // ---------------------------------------------------------------------
  // Package minimum and base rate
  // ---------------------------------------------------------------------
  const totalRefs = amountRefs([...floorClaims, ...askClaims]);
  const baseRefs = amountRefs([
    ...floorClaims,
    ...askClaims,
    ...(profileFloorItem ? [profileFloorItem] : []),
  ]);
  const componentRefs = amountRefs([
    ...feeClaims,
    ...(profileUpliftItem ? [profileUpliftItem] : []),
  ]);
  const decomposition = singleDecomposition(totalRefs, baseRefs, componentRefs);

  let packageMinimum: MoneyFact | null = null;
  let packageMinimumIsDerived = false;
  let baseFromTotal: MoneyFact | null = null;
  let statedTotalCents: number | null = null;

  if (decomposition) {
    const { total, base, component } = decomposition;
    statedTotalCents = total.value;
    packageMinimum = fact(
      total.value,
      'Package minimum (stated all-in)',
      basisFor(total.ref.party),
      'evidenced',
      [total.ref.claim, base.ref.claim, component.ref.claim],
      'The all-in figure is counted once; its components are not added again.',
    );
    baseFromTotal = fact(
      base.value,
      'Creator base rate',
      basisFor(base.ref.party),
      'stated',
      [base.ref.claim],
    );
    mark(total.ref.claim, true, 'Stated all-in minimum');
    mark(base.ref.claim, true, 'Base component of the stated minimum');
    mark(component.ref.claim, true, 'Rights component of the stated minimum');
  }

  // The all-in claim is a total, not another floor or ask. Keeping it in both
  // lists would count it twice and could fake a floor conflict.
  const totalClaimId = decomposition?.total.ref.claim.id ?? null;
  const remainingFloorClaims = floorClaims.filter((item) => item.claim.id !== totalClaimId);
  const remainingAskClaims = askClaims.filter((item) => item.claim.id !== totalClaimId);

  const floorValues = uniqueCents(remainingFloorClaims.map((item) => item.cents));
  let creatorFloor: MoneyFact | null = null;
  if (floorValues.length === 1) {
    const cents = floorValues[0];
    creatorFloor = fact(
      cents,
      'Creator floor',
      basisFor(remainingFloorClaims.find((item) => item.cents === cents)?.party ?? null),
      'stated',
      remainingFloorClaims.filter((item) => item.cents === cents).map((item) => item.claim),
    );
    remainingFloorClaims.forEach((item) => mark(item.claim, true, 'Creator-side floor'));
  } else if (floorValues.length > 1) {
    missing.push({
      code: 'creator-floor-conflict',
      message: `Creator-side floor statements disagree (${floorValues
        .map((cents) => formatAmount(cents, currency))
        .join(', ')}); no single floor is established.`,
    });
    remainingFloorClaims.forEach((item) => mark(item.claim, false, 'Conflicting creator floor'));
  } else if (isCents(profileFloorCents)) {
    creatorFloor = fact(
      profileFloorCents,
      'Creator profile floor',
      'profile',
      'stated',
      profileFloorClaims,
      'From the creator profile, not a deal-specific statement.',
    );
    if (profileFloorItem) mark(profileFloorItem.claim, true, 'Profile fallback floor');
  }

  let creatorBaseRate: MoneyFact | null = baseFromTotal;
  if (!creatorBaseRate) {
    if (floorValues.length === 1) {
      const cents = floorValues[0];
      creatorBaseRate = fact(
        cents,
        'Creator base rate',
        basisFor(remainingFloorClaims.find((item) => item.cents === cents)?.party ?? null),
        'stated',
        remainingFloorClaims.filter((item) => item.cents === cents).map((item) => item.claim),
      );
      remainingFloorClaims.forEach((item) => mark(item.claim, true, 'Creator-side base rate'));
    } else if (floorValues.length > 1) {
      // Already reported as a conflict; no base is invented from it.
    } else {
      const askValues = uniqueCents(remainingAskClaims.map((item) => item.cents));
      const askCents = maxCents(askValues);
      const reference = addCents(profileFloorCents, applicableRightsTotal);
      if (isCents(askCents)) {
        if (isCents(reference) && askCents > reference) {
          if (isCents(profileFloorCents)) {
            creatorBaseRate = fact(
              profileFloorCents,
              'Creator base rate',
              'profile',
              'stated',
              profileFloorClaims,
              'The deal-specific ask is above base + rights, so it is treated as a target, not a floor.',
            );
            if (profileFloorItem) mark(profileFloorItem.claim, true, 'Base rate from profile');
          }
          assumptions.push({
            code: 'ask-above-requirement',
            message: `The talent-side ask (${formatAmount(askCents, currency)}) is above the evidenced base + rights requirement (${formatAmount(
              reference!,
              currency,
            )}); it is shown as a target, not a mandatory floor.`,
            cents: askCents,
          });
        } else {
          creatorBaseRate = fact(
            askCents,
            'Creator base rate',
            basisFor(remainingAskClaims.find((item) => item.cents === askCents)?.party ?? null),
            'stated',
            remainingAskClaims.filter((item) => item.cents === askCents).map((item) => item.claim),
            'Stated by the creator side as an ask; not a confirmed creator floor.',
          );
          remainingAskClaims
            .filter((item) => item.cents === askCents)
            .forEach((item) => mark(item.claim, true, 'Talent-side organic ask'));
          assumptions.push({
            code: 'ask-as-base',
            message:
              'The organic base is a talent-side ask, not a confirmed creator floor.',
            cents: askCents,
          });
        }
      } else if (isCents(profileFloorCents)) {
        creatorBaseRate = fact(
          profileFloorCents,
          'Creator base rate',
          'profile',
          'stated',
          profileFloorClaims,
          'From the creator profile; no deal-specific rate is on record.',
        );
        if (profileFloorItem) mark(profileFloorItem.claim, true, 'Profile fallback base rate');
      }
    }
  }

  if (!creatorBaseRate) {
    missing.push({
      code: 'creator-base-missing',
      message: 'No creator base rate or floor is on record.',
    });
  }

  // A stated total and its components should agree. If they do not, say so
  // instead of quietly preferring one.
  if (statedTotalCents !== null && creatorBaseRate && applicableRightsTotal !== null) {
    const components = addCents(creatorBaseRate.cents, applicableRightsTotal);
    if (isCents(components) && components !== statedTotalCents) {
      assumptions.push({
        code: 'stated-total-differs-from-components',
        message: `The stated all-in minimum (${formatAmount(
          statedTotalCents,
          currency,
        )}) differs from base + applicable rights (${formatAmount(
          components,
          currency,
        )}); the stated total is shown once and the difference is not added.`,
        cents: components - statedTotalCents,
      });
    }
  }

  // ---------------------------------------------------------------------
  // Manager target
  // ---------------------------------------------------------------------
  let managerTarget: MoneyFact | null = null;
  if (isCents(context.managerTargetCents)) {
    managerTarget = {
      cents: context.managerTargetCents,
      currency,
      label: 'Manager target',
      basis: 'host-provided',
      confidence: 'stated',
      claimIds: [],
      evidence: [],
      caveat: 'Established by the host outside the deal record. A target, never a creator floor.',
    };
  } else {
    const baseIds = new Set(creatorBaseRate?.claimIds ?? []);
    const targetClaims = remainingAskClaims.filter(
      (item) => item.party === 'manager' && !baseIds.has(item.claim.id),
    );
    const targetCents = maxCents(targetClaims.map((item) => item.cents));
    if (isCents(targetCents)) {
      managerTarget = fact(
        targetCents,
        'Manager target',
        'manager-stated',
        'stated',
        targetClaims.filter((item) => item.cents === targetCents).map((item) => item.claim),
        'A negotiating target, not a mandatory creator floor.',
      );
      targetClaims
        .filter((item) => item.cents === targetCents)
        .forEach((item) => mark(item.claim, true, 'Manager negotiating target'));
    }
  }

  // ---------------------------------------------------------------------
  // Requirement options and derived minimum
  // ---------------------------------------------------------------------
  const requirementOptions: RequirementOption[] = [];
  if (packageMinimum && !packageMinimumIsDerived) {
    requirementOptions.push({
      label: 'Stated all-in minimum',
      cents: packageMinimum.cents,
      rightsOptionId: null,
    });
  } else if (creatorBaseRate) {
    const usable = rightsOptions.filter(
      (option) => isCents(option.cents) && option.applicable !== 'no',
    );
    if (usable.length === 0) {
      requirementOptions.push({
        label: 'Base rate only (no priced rights)',
        cents: creatorBaseRate.cents,
        rightsOptionId: null,
      });
    } else {
      for (const option of usable) {
        const total = addCents(creatorBaseRate.cents, option.cents);
        if (total === null) continue;
        requirementOptions.push({
          label: `Base + ${option.label.toLowerCase()}`,
          cents: total,
          rightsOptionId: option.id,
          caveat:
            option.applicable === 'unknown'
              ? 'This rights option is not confirmed to cover the request.'
              : undefined,
        });
      }
    }
  }

  if (!packageMinimum && creatorBaseRate && applicableRightsTotal !== null) {
    const derivedCents = addCents(creatorBaseRate.cents, applicableRightsTotal);
    if (derivedCents !== null) {
      packageMinimum = fact(
        derivedCents,
        'Package minimum (computed: base + rights)',
        'derived',
        'derived',
        [
          ...claims.filter((c) => creatorBaseRate!.claimIds.includes(c.id)),
          ...claims.filter((c) => rightsOptions.some((o) => o.claimIds.includes(c.id))),
        ],
        'No all-in total is stated in the structured record; this is the base rate plus the applicable rights price, counted once.',
      );
      packageMinimumIsDerived = true;
      assumptions.push({
        code: 'base-plus-rights',
        message:
          'No all-in minimum was stated, so the minimum shown is the creator base rate plus the one applicable rights price.',
        cents: derivedCents,
      });
    }
  }

  if (!packageMinimum) {
    missing.push({
      code: 'package-minimum-unknown',
      message:
        'The package minimum cannot be established: a base rate and one applicable rights price are both required.',
    });
  }

  // ---------------------------------------------------------------------
  // Exclusivity and carve-outs
  // ---------------------------------------------------------------------
  const brandDurationClaims = indexed.filter(
    (item) =>
      item.key === 'exclusivity.duration_days' &&
      item.party === 'brand' &&
      isLive(item.claim) &&
      isCents(item.cents),
  );
  const brandDurationValues = uniqueCents(brandDurationClaims.map((item) => item.cents));
  let requestedDays: number | null = null;
  let requestedBasis: FactBasis = 'unknown';
  if (brandDurationValues.length === 1) {
    requestedDays = brandDurationValues[0];
    requestedBasis = 'brand-stated';
    brandDurationClaims.forEach((item) => mark(item.claim, true, 'Brand exclusivity request'));
  } else if (brandDurationValues.length > 1) {
    missing.push({
      code: 'exclusivity-request-conflict',
      message: `Active brand exclusivity durations disagree (${brandDurationValues.join(', ')} days).`,
    });
    brandDurationClaims.forEach((item) => mark(item.claim, false, 'Conflicting brand duration'));
  } else if (isCents(exclusivityRequestedDaysRaw)) {
    requestedDays = exclusivityRequestedDaysRaw;
    requestedBasis = 'deal-terms';
  }

  const capClaims = indexed.filter(
    (item) =>
      item.key === 'exclusivity.max_acceptable_days' &&
      isTalent(item.party) &&
      isLive(item.claim) &&
      isCents(item.cents),
  );
  const capValues = uniqueCents(capClaims.map((item) => item.cents));
  let capDays = minCents(capValues);
  let capBasis: FactBasis = capClaims.some((item) => item.party === 'creator')
    ? 'creator-stated'
    : 'manager-stated';
  if (capValues.length > 1) {
    assumptions.push({
      code: 'most-restrictive-cap',
      message: `Several creator-side exclusivity caps are on record (${capValues.join(
        ', ',
      )} days); the most restrictive is compared.`,
      cents: capDays,
    });
  }
  if (capDays === null) {
    const prefCap = readCents(detail.creator.stated_preferences?.max_exclusivity_days);
    if (prefCap !== null) {
      capDays = prefCap;
      capBasis = 'profile';
    }
  }
  capClaims.forEach((item) => mark(item.claim, true, 'Creator exclusivity cap'));

  const overByDays =
    requestedDays !== null && capDays !== null ? requestedDays - capDays : null;
  const durationStatus: ExclusivityComparison['status'] =
    overByDays === null ? 'unknown' : overByDays > 0 ? 'over' : 'within';

  const rivalClaims = indexed.filter(
    (item) =>
      item.key === 'exclusivity.active_rival_conflict' &&
      isLive(item.claim) &&
      typeof item.claim.value === 'string',
  );
  const namedClaims = indexed.filter(
    (item) =>
      item.key === 'exclusivity.carveout_for' &&
      item.party === 'brand' &&
      isLive(item.claim) &&
      typeof item.claim.value === 'string',
  );
  const grantedClaims = indexed.filter(
    (item) => item.key === 'exclusivity.carveout_granted' && item.party === 'brand' && isLive(item.claim),
  );
  const requestedCarveoutClaims = indexed.filter(
    (item) => item.key === 'exclusivity.carveout_requested' && isTalent(item.party) && isLive(item.claim),
  );

  const rivals = uniqueStrings(rivalClaims.map((item) => String(item.claim.value)));
  const named = uniqueStrings(namedClaims.map((item) => String(item.claim.value)));
  const granted = grantedClaims.some((item) => item.claim.value === true);
  const carveoutRequested = requestedCarveoutClaims.length > 0;

  const rivalCovered = (rival: string) =>
    named.some(
      (name) =>
        name.toLowerCase().includes(rival.toLowerCase()) ||
        rival.toLowerCase().includes(name.toLowerCase()),
    ) || (granted && named.length === 0 && rivals.length === 1);

  const carveOuts: CarveOut[] = [];
  for (const rival of rivals) {
    const covered = rivalCovered(rival);
    const related = [
      ...rivalClaims.filter((item) => String(item.claim.value) === rival),
      ...namedClaims.filter((item) => {
        const name = String(item.claim.value);
        return (
          name.toLowerCase().includes(rival.toLowerCase()) ||
          rival.toLowerCase().includes(name.toLowerCase())
        );
      }),
      ...(covered ? grantedClaims : []),
    ];
    carveOuts.push({
      name: rival,
      status: covered ? 'covered' : 'outstanding',
      evidence: uniqueRefs(related.flatMap((item) => item.claim.evidence ?? [])),
    });
  }
  for (const name of named) {
    if (rivals.some((rival) => name.toLowerCase().includes(rival.toLowerCase()) || rival.toLowerCase().includes(name.toLowerCase()))) {
      continue;
    }
    carveOuts.push({
      name,
      status: 'named',
      evidence: uniqueRefs(
        namedClaims.filter((item) => item.claim.value === name).flatMap((item) => item.claim.evidence ?? []),
      ),
    });
  }
  if (granted) {
    carveOuts.push({
      name: 'Carve-out granted',
      status: 'granted',
      evidence: uniqueRefs(grantedClaims.flatMap((item) => item.claim.evidence ?? [])),
    });
  }
  if (carveoutRequested && rivals.length === 0) {
    carveOuts.push({
      name: 'Carve-out requested (rival not named)',
      status: 'requested',
      evidence: uniqueRefs(requestedCarveoutClaims.flatMap((item) => item.claim.evidence ?? [])),
    });
    missing.push({
      code: 'carveout-rival-unnamed',
      message: 'A carve-out was requested, but no rival obligation is named, so it cannot be checked.',
    });
  }
  for (const item of [...rivalClaims, ...namedClaims, ...grantedClaims, ...requestedCarveoutClaims]) {
    mark(item.claim, true, 'Exclusivity carve-out evidence');
  }

  const outstandingCarveOuts = rivalClaims
    .map((item) => String(item.claim.value))
    .filter((rival, index, all) => all.indexOf(rival) === index && !rivalCovered(rival));
  if (outstandingCarveOuts.length) {
    missing.push({
      code: 'carveout-outstanding',
      message: `No carve-out covers: ${outstandingCarveOuts.join(', ')}.`,
    });
  }

  const exclusivityRequestedForClear =
    (requestedDays !== null && requestedDays > 0) || carveoutRequested;
  const exclusivity: ExclusivityComparison = {
    requestedDays,
    capDays,
    overByDays,
    status: durationStatus,
    requestedBasis,
    capBasis: capDays === null ? 'unknown' : capBasis,
    carveOuts,
    outstandingCarveOuts,
    clear:
      !exclusivityRequestedForClear ||
      (durationStatus === 'within' && outstandingCarveOuts.length === 0),
    caveat:
      durationStatus === 'within' && outstandingCarveOuts.length > 0
        ? 'The duration fits, but an obligation is still not carved out.'
        : undefined,
  };
  if (requestedDays !== null && capDays === null) {
    missing.push({
      code: 'exclusivity-cap-missing',
      message: 'The brand requests exclusivity, but no creator maximum is on record.',
    });
  }

  // ---------------------------------------------------------------------
  // Consent (never inferred from money)
  // ---------------------------------------------------------------------
  const objections = claims.filter(
    (claim) =>
      !claim.valid_to &&
      partyOf(claim) === 'creator' &&
      (claim.modality === 'rejected' || claim.predicate === 'objection'),
  );
  const consent = {
    established: false,
    note: objections.length
      ? 'The creator has an objection on record. No creator consent is established.'
      : 'No creator consent is established here. Meeting a monetary minimum is not consent or commercial permission.',
  };

  // ---------------------------------------------------------------------
  // Staleness
  // ---------------------------------------------------------------------
  // These figures are always computed from the current `detail.state`. What can be out of date
  // is the recommendation they sit beside, so the reasons describe the recommendation.
  const staleReasons: string[] = [];
  if (context.stale === true) staleReasons.push('The recommendation on this deal is out of date.');
  const decision = context.decision ?? null;
  if (
    decision?.state_hash &&
    detail.state.state_hash &&
    decision.state_hash !== detail.state.state_hash
  ) {
    staleReasons.push('The recommendation was made from a different deal state.');
  }
  if (decision && events.length) {
    const newest = events.reduce((a, b) =>
      Date.parse(b.occurred_at) > Date.parse(a.occurred_at) ? b : a,
    );
    if (Date.parse(newest.occurred_at) > Date.parse(decision.created_at)) {
      staleReasons.push(
        `A newer ${newest.kind.replaceAll('_', ' ')} (dated ${newest.occurred_at.slice(0, 10)}) arrived after the recommendation.`,
      );
    }
  }
  const stale = staleReasons.length > 0;

  // ---------------------------------------------------------------------
  // Gap and headline
  // ---------------------------------------------------------------------
  const blockingContradiction = missing.some((item) =>
    ['brand-offer-conflict', 'brand-ceiling-below-offer', 'creator-floor-conflict'].includes(item.code),
  );

  let status: ViabilityStatus = 'unknown';
  let shortfallCents: number | null = null;
  let surplusCents: number | null = null;
  if (!blockingContradiction && brandOffer && packageMinimum) {
    const difference = brandOffer.cents - packageMinimum.cents;
    if (difference < 0) {
      status = 'shortfall';
      shortfallCents = -difference;
    } else if (difference === 0) {
      status = 'meets-minimum';
    } else {
      status = 'surplus';
      surplusCents = difference;
    }
  }

  const minimumWord = packageMinimumIsDerived ? 'computed minimum' : 'stated minimum';
  let headline: string;
  if (status === 'shortfall' && brandOffer && packageMinimum && shortfallCents !== null) {
    headline = `Brand offer ${formatAmount(brandOffer.cents, currency)} is ${formatAmount(
      shortfallCents,
      currency,
    )} below the ${minimumWord} ${formatAmount(packageMinimum.cents, currency)}.`;
  } else if (status === 'meets-minimum' && brandOffer && packageMinimum) {
    headline = `Brand offer ${formatAmount(brandOffer.cents, currency)} meets the ${minimumWord} ${formatAmount(
      packageMinimum.cents,
      currency,
    )}. That is not creator consent or commercial permission.`;
  } else if (status === 'surplus' && brandOffer && packageMinimum && surplusCents !== null) {
    headline = `Brand offer ${formatAmount(brandOffer.cents, currency)} is ${formatAmount(
      surplusCents,
      currency,
    )} above the ${minimumWord} ${formatAmount(packageMinimum.cents, currency)}. That is not creator consent or commercial permission.`;
  } else {
    headline = `No reliable commercial gap yet: ${
      missing[0]?.message ?? 'the record is incomplete'
    }`;
  }

  // ---------------------------------------------------------------------
  // Source audit
  // ---------------------------------------------------------------------
  const defaultReason = (claim: Claim): string => {
    if (claim.valid_to) return `Superseded at ${claim.valid_to}`;
    if (claim.modality === 'rejected') return 'Rejected position, not a live term';
    if (claim.modality === 'retracted') return 'Retracted position';
    if (claim.modality === 'hearsay_relay') return 'Hearsay relay, not a first-hand position';
    return 'Considered; not used for a monetary conclusion';
  };
  const sources: SourceClaim[] = claims
    .filter((claim) => RELEVANT_SUBJECTS.has(claim.subject))
    .map((claim) => {
      const marked = marks.get(claim.id);
      return {
        claimId: claim.id,
        subject: claim.subject,
        predicate: claim.predicate,
        party: partyOf(claim),
        value: valueText(claim.value),
        status: claim.status,
        modality: claim.modality ?? null,
        authority: claim.authority ?? null,
        evidence: claim.evidence ?? [],
        used: marked?.used ?? false,
        reason: marked?.reason ?? defaultReason(claim),
      };
    });

  return {
    status,
    headline,
    currency,
    brandOffer,
    brandCeiling,
    brandRightsCompensation,
    creatorBaseRate,
    creatorFloor,
    managerTarget,
    packageMinimum,
    packageMinimumIsDerived,
    requirementOptions,
    rights,
    applicableRightsTotal,
    shortfallCents,
    surplusCents,
    exclusivity,
    missing,
    assumptions,
    sources,
    stale,
    staleReasons,
    provenance: context.provenance ?? 'recomputed',
    consent,
  };
}
