export function isDateLike(value: string): boolean {
  return /^\d{4}-?\d{2}-?\d{2}$/.test(value);
}

export function normalizeDate(value: string): string {
  return value.replaceAll('-', '');
}

const shanghaiDate = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
});

export function formatChinaDate(timestamp: number): string {
  return shanghaiDate.format(timestamp);
}
