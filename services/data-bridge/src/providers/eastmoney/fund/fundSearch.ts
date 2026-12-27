import { fetchText } from '../eastmoneyRequest.js';
import { toStringValue } from './fundParsing.js';

interface FundCodeSearchItem {
  code: string;
  shortName: string;
  name: string;
  type: string;
  pinyin: string;
}

let fundCodeSearchCache: { items: FundCodeSearchItem[]; expiresAt: number } | null = null;

export async function fetchFundCodeSearchList(): Promise<FundCodeSearchItem[]> {
  if (fundCodeSearchCache && Date.now() < fundCodeSearchCache.expiresAt) {
    return fundCodeSearchCache.items;
  }

  const text = await fetchText('https://fund.eastmoney.com/js/fundcode_search.js');
  const match = text.match(/var\s+r\s*=\s*(\[[\s\S]*?\]);/);
  if (!match) {
    throw new Error('Unable to parse EastMoney fund search list');
  }

  const raw = JSON.parse(match[1]) as unknown[];
  const items = raw
    .filter(Array.isArray)
    .map((item) => item as unknown[])
    .map((item) => ({
      code: toStringValue(item.at(0)),
      shortName: toStringValue(item.at(1)),
      name: toStringValue(item.at(2)),
      type: toStringValue(item.at(3)),
      pinyin: toStringValue(item.at(4)),
    }))
    .filter((item) => item.code && item.name);

  fundCodeSearchCache = {
    items,
    expiresAt: Date.now() + 24 * 60 * 60 * 1000,
  };
  return items;
}
