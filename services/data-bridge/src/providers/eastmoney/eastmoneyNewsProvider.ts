import type { NewsItemDto, NewsListDto, NewsProvider } from '../types.js';
import { fetchText } from './eastmoneyRequest.js';

import { formatNewsTime, toNullableString, toString } from '../../cleaning/news.js';

export class EastMoneyNewsProvider implements NewsProvider {
  readonly name = 'eastmoney';

  async flashNews(count = 30): Promise<NewsListDto> {
    try {
      const url = `https://newsapi.eastmoney.com/kuaixun/v1/getlist_102_ajaxResult_${count}_1_.html`;
      const text = await fetchText(url);
      const match = text.match(/ajaxResult\s*=\s*(\{.*\})\s*;?\s*$/s);
      const payload = match ? (JSON.parse(match[1]) as Record<string, unknown>) : (JSON.parse(text) as Record<string, unknown>);

      const newsList = (payload.LivesList ?? payload.data ?? payload.list ?? []) as Record<string, unknown>[];

      const items: NewsItemDto[] = (Array.isArray(newsList) ? newsList : [])
        .map((item) => ({
          title: toString(item.title ?? item.digest ?? item.simtitle),
          summary: toNullableString(item.digest ?? item.summary),
          url: toNullableString(item.url),
          source: '东方财富',
          publishedAt: formatNewsTime(item.showtime ?? item.time ?? item.ctime),
        }))
        .filter((item) => item.title);

      return { items };
    } catch {
      return { items: [] };
    }
  }
}
