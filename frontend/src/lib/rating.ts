/** The app's 4-step verdict scale, mapped onto MovieLens' 0.5–5 star ratings. */
export type Verdict = { key: string; label: string; value: number; color: string; emoji: string; blurb: string };

export const VERDICTS: Verdict[] = [
  { key: "pass", label: "Pass", value: 1.5, color: "var(--color-pass)", emoji: "👎", blurb: "Not for me" },
  { key: "decent", label: "Decent", value: 3, color: "var(--color-decent)", emoji: "🍿", blurb: "One-time watch" },
  { key: "loved", label: "Loved it", value: 4, color: "var(--color-loved)", emoji: "🔥", blurb: "Highly recommend" },
  { key: "master", label: "Masterpiece", value: 5, color: "var(--color-master)", emoji: "👑", blurb: "All-time great" },
];

export function verdictFor(rating: number | null | undefined): Verdict | null {
  if (rating == null) return null;
  if (rating < 2.5) return VERDICTS[0];
  if (rating < 3.5) return VERDICTS[1];
  if (rating < 4.5) return VERDICTS[2];
  return VERDICTS[3];
}

/** 0–100 "match" style score from a 0.5–5 rating. */
export function pct(rating: number) {
  return Math.round(((rating - 0.5) / 4.5) * 100);
}
