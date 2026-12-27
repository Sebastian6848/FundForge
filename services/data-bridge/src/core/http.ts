import { AppError } from './errors.js';

const DEFAULT_HEADERS = {
  'User-Agent':
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
  Accept: '*/*',
};

export async function fetchText(url: string, timeoutMs = 10000, referer?: string): Promise<string> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      headers: referer ? { ...DEFAULT_HEADERS, Referer: referer } : DEFAULT_HEADERS,
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new AppError('PROVIDER_UNAVAILABLE', `Provider HTTP ${response.status}`, 502, {
        url,
        status: response.status,
      });
    }

    return await response.text();
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchJson(url: string, timeoutMs = 10000, referer?: string): Promise<Record<string, unknown>> {
  const text = await fetchText(url, timeoutMs, referer);
  return JSON.parse(text) as Record<string, unknown>;
}
