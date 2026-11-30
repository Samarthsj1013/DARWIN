/** Preserve missing evidence rather than presenting it as zero. */
export function metric(value: number | null | undefined, digits = 3): string {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(digits);
}
