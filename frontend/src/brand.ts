/**
 * The only place the product name lives. W10 owns the final name and brand;
 * changing these values renames the whole app, including the tab title.
 */
export const brand = {
  name: 'Tempo',
  tagline: 'The right move, at the right time.',
  /** The owner selected the name in W10; the logo is still undecided. */
  provisional: false,
} as const;
