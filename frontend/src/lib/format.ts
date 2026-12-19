/** Deal times are shown in Eastern Time on every machine, matching the fixtures and the demo. */
const zone = 'America/New_York';

export const money = (cents: number) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: cents % 100 === 0 ? 0 : 2,
  }).format(cents / 100);

export const day = (iso: string) =>
  new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: zone }).format(new Date(iso));

export const dayTime = (iso: string) =>
  `${new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: zone,
  }).format(new Date(iso))} ET`;

/** Bands proposed in the experience spec, pending W1 confirmation. Never a probability. */
export const strengthWord = (confidence: number) =>
  confidence >= 0.75 ? 'Strong' : confidence >= 0.5 ? 'Moderate' : 'Weak';

export const strength = (confidence: number) =>
  `${strengthWord(confidence)}, ${confidence.toFixed(2)} heuristic`;

export const sentenceCase = (id: string) => {
  const words = id.replaceAll('_', ' ').replaceAll('.', ' ').trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
};
