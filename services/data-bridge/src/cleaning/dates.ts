export function isDateLike(value: string): boolean {
  return /^\d{4}-?\d{2}-?\d{2}$/.test(value);
}

export function normalizeDate(value: string): string {
  return value.replaceAll('-', '');
}
