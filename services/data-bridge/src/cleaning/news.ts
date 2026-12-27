export function toString(value: unknown): string {
  return value == null ? '' : String(value);
}

export function toNullableString(value: unknown): string | null {
  if (value == null || value === '') return null;
  return String(value);
}

export function formatNewsTime(value: unknown): string | null {
  if (value == null || value === '') return null;
  if (typeof value === 'number' || /^\d+$/.test(String(value))) {
    let ts = Number(value);
    if (!Number.isFinite(ts)) return null;
    if (ts > 10_000_000_000) ts = Math.floor(ts / 1000);
    return new Date(ts * 1000).toISOString().slice(0, 19).replace('T', ' ');
  }

  const text = String(value).trim();
  if (/^\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{1,2}/.test(text)) {
    return text.split(':').length >= 3 ? text : `${text}:00`;
  }
  if (/^\d{1,2}:\d{1,2}/.test(text)) {
    return `${new Date().toISOString().slice(0, 10)} ${text}:00`;
  }
  return text;
}
