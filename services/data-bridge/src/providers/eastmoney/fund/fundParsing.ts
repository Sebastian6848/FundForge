import type { FundNavHistoryDto } from '../../../types/fund.js';
import type { FundNavHistoryOptions } from '../../types.js';
import { parseJsJson, parseJsString } from '../eastmoneyRequest.js';

export function safeParseJsJson<T>(script: string, variableName: string, fallback: T): T {
  try {
    return parseJsJson<T>(script, variableName);
  } catch {
    return fallback;
  }
}

export function safeParseJsString(script: string, variableName: string): string | null {
  try {
    return parseJsString(script, variableName);
  } catch {
    return null;
  }
}

export function parseOptionalNumber(script: string, variableName: string): number | null {
  // Use regex to directly extract the value – more robust than extractJsAssignment
  const regex = new RegExp(`var\\s+${escapeRegExp(variableName)}\\s*=\\s*([^;]*);`);
  const match = script.match(regex);
  if (!match) return null;

  let raw = match[1].trim();
  // Unquote if quoted
  if ((raw.startsWith('"') && raw.endsWith('"')) || (raw.startsWith("'") && raw.endsWith("'"))) {
    raw = raw.slice(1, -1);
  }
  const num = Number(raw);
  return Number.isFinite(num) ? num : null;
}

export function parseOptionalString(script: string, variableName: string): string | null {
  // Use regex to extract string values like var name = "value";
  const regex = new RegExp(`var\\s+${escapeRegExp(variableName)}\\s*=\\s*([^;]*);`);
  const match = script.match(regex);
  if (!match) return null;

  let raw = match[1].trim();
  // Unquote if quoted
  if ((raw.startsWith('"') && raw.endsWith('"')) || (raw.startsWith("'") && raw.endsWith("'"))) {
    raw = raw.slice(1, -1);
  }
  return raw || null;
}

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export function parseJsValueByRegex<T>(script: string, variableName: string, fallback: T): T {
  // Match var NAME = VALUE; — VALUE may contain newlines (large arrays).
  const regex = new RegExp(`var\\s+${escapeRegExp(variableName)}\\s*=\\s*([\\s\\S]*?);`);
  const match = script.match(regex);
  if (!match) return fallback;
  try {
    return JSON.parse(match[1].trim()) as T;
  } catch {
    // EastMoney JS sometimes uses single quotes; JSON.parse needs double quotes.
    try {
      const withDoubleQuotes = match[1].trim().replace(/'/g, '"');
      return JSON.parse(withDoubleQuotes) as T;
    } catch {
      return fallback;
    }
  }
}

export function parseJsArrayValue(script: string, variableName: string): string[] {
  const raw = parseJsValueByRegex<unknown[]>(script, variableName, []);
  if (!Array.isArray(raw)) return [];
  return raw.map((item: unknown) => String(item));
}

export function normalizeStockCode(rawCode: string): string {
  if (rawCode.endsWith('116') && rawCode.length > 3) {
    return rawCode.slice(0, -3).padStart(5, '0');
  }
  if (rawCode.length > 1) {
    return rawCode.slice(0, -1).padStart(6, '0');
  }
  return rawCode.padStart(6, '0');
}


export function firstString(...values: (string | null | undefined)[]): string | null {
  return values.find((value): value is string => Boolean(value)) ?? null;
}

export function managerCompany(managers: Record<string, unknown>[]): string | null {
  for (const manager of managers) {
    const company = toNullableString(manager.company ?? manager.jjgs ?? manager.COMPANY);
    if (company) {
      return company;
    }
  }
  return null;
}

export function latestScaleValue(scale: Record<string, unknown>): string | null {
  const series = scale.series;
  if (!Array.isArray(series)) {
    return null;
  }

  const first = series[0];
  if (!first || typeof first !== 'object') {
    return null;
  }

  const data = (first as Record<string, unknown>).data;
  if (!Array.isArray(data) || data.length === 0) {
    return null;
  }

  const last = data.at(-1);
  if (!last || typeof last !== 'object') {
    return null;
  }

  return toNullableString((last as Record<string, unknown>).y);
}

export function formatChinaDate(timestamp: number): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(timestamp));
}

export function filterNavHistory(data: FundNavHistoryDto, range: FundNavHistoryOptions): FundNavHistoryDto {
  const start = range.startDate ? normalizeDate(range.startDate) : null;
  const end = range.endDate ? normalizeDate(range.endDate) : null;

  if (!start && !end) {
    return data;
  }

  return {
    ...data,
    items: data.items.filter((item) => {
      const date = normalizeDate(item.date);
      return (!start || date >= start) && (!end || date <= end);
    }),
  };
}

function normalizeDate(value: string): string {
  return value.replaceAll('-', '');
}

export function toStringValue(value: unknown): string {
  return value == null ? '' : String(value);
}

export function toNullableString(value: unknown): string | null {
  return value == null || value === '' ? null : String(value);
}

export function toNumberValue(value: unknown): number {
  const num = Number(value);
  return Number.isFinite(num) ? num : 0;
}

export function toNullableNumber(value: unknown): number | null {
  if (value == null || value === '') {
    return null;
  }
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}
