import assert from 'node:assert/strict';
import test from 'node:test';
import { EastMoneyFundProvider } from '../../src/providers/eastmoney/fund/eastmoneyFundProvider.ts';
import { EastMoneyMarketProvider } from '../../src/providers/eastmoney/eastmoneyMarketProvider.ts';

test('并发分区共享同一基金脚本，保留缺失占比并过滤无效净值', async t => {
  const script = [
    'var fS_name = "测试";',
    'var fS_code = "000001";',
    'var stockCodes = ["6005191","0008580"];',
    'var Data_InverstPositionDetail = {"0008580":{"zhanbijjzc":0.5}};',
    'var Data_netWorthTrend = [{"x":1704067200000,"y":null},{"x":1704153600000,"y":1.2}];',
    'var Data_ACWorthTrend = [];'
  ].join('\n');
  const request = t.mock.method(globalThis, 'fetch', async () => new Response(script));
  const provider = new EastMoneyFundProvider();
  const [holdings, history] = await Promise.all([
    provider.holdings('000001'), provider.navHistory('000001'), provider.performance('000001')
  ]);
  assert.equal(request.mock.callCount(), 1);
  assert.deepEqual(holdings.items.map(item => item.ratio), [null, 0.005]);
  assert.deepEqual(history.items.map(item => item.nav), [1.2]);
  await provider.performance('000001');
  assert.equal(request.mock.callCount(), 2);
});

test('脚本失败后释放在途请求，下一次能够重试', async t => {
  const request = t.mock.method(globalThis, 'fetch', async () => new Response('', { status: 503 }));
  const provider = new EastMoneyFundProvider();
  await assert.rejects(provider.performance('000001'));
  await assert.rejects(provider.performance('000001'));
  assert.equal(request.mock.callCount(), 2);
});

test('板块名称读取 f58', async t => {
  t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify({
    data: { f57: 'BK0001', f58: '测试板块', diff: [] }
  })));
  const result = await new EastMoneyMarketProvider().sectorConstituents('BK0001');
  assert.equal(result.sectorName, '测试板块');
});
