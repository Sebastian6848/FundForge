import type { NewsItemDto, NewsListDto, NewsProvider } from '../types.js';
import { fetchJson } from '../../core/http.js';
import { formatNewsTime, toNullableString, toString } from '../../cleaning/news.js';

export class BaiduNewsProvider implements NewsProvider {
  readonly name = 'baidu';

  async flashNews(count = 30): Promise<NewsListDto> {
    try {
      const params = new URLSearchParams({
        rn: String(count),
        pn: '0',
        tag: 'A股',
        finClientType: 'pc',
      });
      const payload = await fetchJson(`https://finance.pae.baidu.com/selfselect/expressnews?${params.toString()}`);

      if (payload.ResultCode !== '0') {
        return { items: [] };
      }

      const newsList = getNested(payload, ['Result', 'content', 'list'], []) as Record<string, unknown>[];

      const items: NewsItemDto[] = (Array.isArray(newsList) ? newsList : [])
        .map((item) => {
          let title = toString(item.title ?? '');
          if (!title && (item.content as Record<string, unknown>)?.items) {
            const contentItems = (item.content as Record<string, unknown>).items as Record<string, unknown>[];
            if (contentItems && contentItems.length > 0) {
              title = toString(contentItems[0].data ?? '');
            }
          }
          return {
            title,
            summary: toNullableString(item.evaluate),
            url: toNullableString(item.url),
            source: '百度股市通',
            publishedAt: formatNewsTime(item.publish_time),
          };
        })
        .filter((item) => item.title);

      return { items };
    } catch {
      return { items: [] };
    }
  }
}

function getNested(obj: Record<string, unknown>, keys: string[], fallback: unknown): unknown {
  let current: unknown = obj;
  for (const key of keys) {
    if (current && typeof current === 'object' && key in (current as Record<string, unknown>)) {
      current = (current as Record<string, unknown>)[key];
    } else {
      return fallback;
    }
  }
  return current;
}
