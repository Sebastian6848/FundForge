import assert from 'node:assert/strict';
import test from 'node:test';
import { StockSdkFundProvider } from '../../src/providers/stock-sdk/index.ts';
import { getStockSdk } from '../../src/providers/stock-sdk/stockSdkClient.ts';

test('净值时间戳先转上海日期再过滤日期范围', async t => {
  t.mock.method(getStockSdk().fund, 'navHistory', async () => ({
    code: '000001',
    items: [
      { date: '2026-12-28', timestamp: 1798473600000, nav: 2 },
      { date: '2026-12-30', nav: 3 },
    ],
  }));
  const provider = new StockSdkFundProvider();
  const result = await provider.navHistory('000001', { startDate: '20261229' });
  assert.deepEqual(result.items.map(x => x.date), ['2026-12-29', '2026-12-30']);
});
