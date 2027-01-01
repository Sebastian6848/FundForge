const after = [
  ['after1', '后 1 日', 'heat'],
  ['after5', '后 5 日', 'heat'],
  ['after10', '后 10 日', 'heat'],
]
export const eventTables = {
  bill: {
    priority: ['value', 'detail', 'buy', 'sell'],
    name: '龙虎榜',
    columns: [
      ['date', '交易日'],
      ['value', '净买额', 'amount'],
      ['buy', '买入额', 'money'],
      ['sell', '卖出额', 'money'],
      ['detail', '上榜原因', 'text'],
      ...after,
    ],
  },
  block: {
    priority: ['value', 'premium', 'price', 'volume'],
    name: '大宗交易',
    columns: [
      ['date', '交易日'],
      ['value', '成交额', 'amount'],
      ['price', '成交价 / 元', 'price'],
      ['volume', '成交量 / 万股', 'volume'],
      ['premium', '折溢价率', 'signed'],
      ['detail', '交易席位', 'seats'],
      ...after,
    ],
  },
  changes: {
    priority: ['value', 'detail', 'change_pct', 'holding'],
    name: '增减持',
    columns: [
      ['date', '公告日'],
      ['value', '变动 / 万股', 'shares'],
      ['detail', '股东', 'text'],
      ['method', '变动方式'],
      ['start', '变动区间', 'period'],
      ['average_price', '均价 / 元', 'price'],
      ['change_pct', '占总股本', 'ratio'],
      ['holding', '变动后 / 万股', 'quantity'],
      ['holding_pct', '变动后持股比', 'ratio'],
    ],
  },
  unlock: {
    priority: ['value', 'market_cap', 'total_pct', 'detail'],
    name: '解禁',
    columns: [
      ['date', '解禁日'],
      ['value', '解禁 / 万股', 'shares'],
      ['market_cap', '解禁市值', 'money'],
      ['detail', '股份类型', 'text'],
      ['holders', '股东 / 户'],
      ['total_pct', '占总股本', 'ratio'],
      ['float_pct', '占流通股', 'ratio'],
      ['before20', '前 20 日', 'heat'],
      ['after20', '后 20 日', 'heat'],
    ],
  },
}
