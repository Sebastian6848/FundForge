import type { NewsItemDto, NewsListDto, NewsProvider } from '../types.js';
import { fetchJson } from '../../core/http.js';
import { formatNewsTime, toNullableString, toString } from '../../cleaning/news.js';

export class ClsNewsProvider implements NewsProvider {
  readonly name = 'cls';

  async flashNews(count = 30): Promise<NewsListDto> {
    try {
      const url = 'https://www.cls.cn/nodeapi/telegraphList';
      const params = new URLSearchParams({
        app: 'CailianpressWeb',
        category: '',
        lastTime: '',
        last_time: '',
        os: 'web',
        refresh_type: '1',
        rn: String(count),
        sv: '8.4.6',
      });

      const payload = await fetchJson(`${url}?${params.toString()}`);
      const data = (payload.data ?? {}) as Record<string, unknown>;
      const newsList = (data.roll_data ?? data.telegram ?? data.list ?? []) as Record<string, unknown>[];

      const items: NewsItemDto[] = (Array.isArray(newsList) ? newsList : [])
        .map((item) => ({
          title: toString(item.content ?? item.title ?? item.brief),
          summary: toNullableString(item.brief ?? item.summary),
          url: toNullableString(item.url),
          source: '财联社',
          publishedAt: formatNewsTime(item.ctime ?? item.time ?? item.created_at),
        }))
        .filter((item) => item.title);

      return { items };
    } catch {
      return { items: [] };
    }
  }
}
