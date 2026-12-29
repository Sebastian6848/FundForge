import assert from 'node:assert/strict'
import test from 'node:test'
import { tradingDate } from '../../src/shared/dates.js'
import { externalLink, escapeHtml } from '../../src/shared/content.js'

test('上海午夜后交易日已切换', () => {
  assert.equal(tradingDate(new Date('2026-01-01T16:00:00Z')), '2026-01-02')
})

test('上游链接和图表名称按纯文本处理', () => {
  assert.equal(externalLink('javascript:alert(1)'), undefined)
  assert.equal(externalLink('https://example.org/news'), 'https://example.org/news')
  assert.equal(escapeHtml('<b>A&B</b>'), '&lt;b&gt;A&amp;B&lt;/b&gt;')
})
