import type { FundRankingPage } from './fundRanking.js';
import type {
  FundAssetAllocationDto,
  FundDividendListDto,
  FundEstimateDto,
  FundBasicDto,
  FundHolderStructureDto,
  FundHoldingsDto,
  FundHoldingItemDto,
  FundManagerDto,
  FundManagersDto,
  FundNavHistoryDto,
  FundNavPointDto,
  FundPerformanceDto,
  FundPerformanceEvaluationDto,
  FundPositionTrendItemDto,
  FundRankHistoryDto,
  FundScaleFluctuationDto,
  FundScreeningSnapshotDto,
  FundScreeningSnapshotItemDto,
  FundSearchResultDto,
  FundSubscriptionRedemptionDto,
  FundTotalReturnTrendDto,
} from '../../../types/fund.js';
import { AppError } from '../../../core/errors.js';
import type { FundNavHistoryOptions, FundProvider, FundScreeningSnapshotOptions } from '../../types.js';
import {
  fetchText,
  parseJsonpObject,
  parseJsJson,
  parseJsString,
} from '../eastmoneyRequest.js';
import { fetchFundCodeSearchList } from './fundSearch.js';
import {
  appendUniqueFundItems,
  chunkArray,
  normalizeScreeningTypes,
  normalizePageSize,
  fetchFundRankingPage,
} from './fundRanking.js';
import {
  safeParseJsJson,
  safeParseJsString,
  parseOptionalNumber,
  parseOptionalString,
  parseJsValueByRegex,
  parseJsArrayValue,
  normalizeStockCode,
  firstString,
  managerCompany,
  latestScaleValue,
  formatChinaDate,
  filterNavHistory,
  toStringValue,
  toNullableString,
  toNumberValue,
  toNullableNumber,
} from './fundParsing.js';

interface EastMoneyNavPoint {
  x?: number;
  y?: number;
  equityReturn?: number;
  unitMoney?: string;
}

type EastMoneyAccNavPoint = [number, number];

export class EastMoneyFundProvider implements FundProvider {
  readonly name = 'eastmoney';

  async search(keyword: string): Promise<FundSearchResultDto> {
    const normalized = keyword.trim();
    if (!normalized) {
      return { items: [] };
    }

    const funds = await fetchFundCodeSearchList();
    const lower = normalized.toLowerCase();
    const padded = /^\d{1,6}$/.test(normalized) ? normalized.padStart(6, '0') : normalized;

    const items = funds
      .map((item) => {
        let score = 0;
        if (item.code.startsWith(normalized) || item.code.startsWith(padded)) {
          score = 100;
        } else if (item.name.includes(normalized)) {
          score = 80;
        } else if (item.shortName.toLowerCase().includes(lower)) {
          score = 60;
        } else if (item.pinyin.toLowerCase().includes(lower)) {
          score = 40;
        }
        return { ...item, score };
      })
      .filter((item) => item.score > 0)
      .sort((a, b) => b.score - a.score || a.code.localeCompare(b.code))
      .slice(0, 20)
      .map((item) => ({
        code: item.code,
        name: item.name,
        type: item.type,
        pinyin: item.pinyin,
        source: this.name,
      }));

    return { items };
  }

  async estimate(code: string): Promise<FundEstimateDto> {
    const url = `https://fundgz.1234567.com.cn/js/${code}.js`;
    const json = parseJsonpObject(await fetchText(url));

    return {
      code: toStringValue(json.fundcode || code),
      name: toNullableString(json.name),
      navDate: toNullableString(json.jzrq),
      nav: toNullableNumber(json.dwjz),
      estimatedNav: toNullableNumber(json.gsz),
      estimatedChangePercent: toNullableNumber(json.gszzl),
      estimateTime: toNullableString(json.gztime),
    };
  }

  async navHistory(code: string, options: FundNavHistoryOptions = {}): Promise<FundNavHistoryDto> {
    const url = `https://fund.eastmoney.com/pingzhongdata/${code}.js`;
    const script = await fetchText(url);
    const name = parseJsString(script, 'fS_name');
    const parsedCode = parseJsString(script, 'fS_code') || code;
    if (/\bvar\s+ishb\s*=\s*['"]?true\b/.test(script) || name?.includes('货币')) {
      return { code: parsedCode, name, items: [] };
    }
    const navTrend = parseJsJson<EastMoneyNavPoint[]>(script, 'Data_netWorthTrend');
    const accTrend = parseJsJson<EastMoneyAccNavPoint[]>(script, 'Data_ACWorthTrend');
    const accByTimestamp = new Map<number, number | null>(
      accTrend.map((item) => [Number(item[0]), toNullableNumber(item[1])])
    );

    const items = navTrend.map((item): FundNavPointDto => {
      const timestamp = toNullableNumber(item.x);
      return {
        date: timestamp ? formatChinaDate(timestamp) : '',
        timestamp,
        nav: toNumberValue(item.y),
        accNav: timestamp == null ? null : accByTimestamp.get(timestamp) ?? null,
        dailyReturn: toNullableNumber(item.equityReturn),
        unitMoney: toStringValue(item.unitMoney),
      };
    });

    return filterNavHistory({
      code: parsedCode,
      name,
      items,
    }, options);
  }

  async basic(code: string): Promise<FundBasicDto> {
    const script = await this.fetchFundDetailScript(code);
    const fundListItem = (await fetchFundCodeSearchList()).find((item) => item.code === code);
    const managers = safeParseJsJson<Record<string, unknown>[]>(script, 'Data_currentFundManager', []);
    const managerNames = managers
      .map((manager) => toNullableString(manager.name ?? manager.NAME ?? manager.fname))
      .filter((name): name is string => Boolean(name));

    // Parse rates: var fund_sourceRate="1.00"; var fund_Rate="0.10";
    const originalRate = parseOptionalString(script, 'fund_sourceRate');
    const currentRate = parseOptionalString(script, 'fund_Rate');
    const minSubAmount = parseOptionalString(script, 'fund_minsg');
    const isHBStr = parseOptionalString(script, 'ishb');
    const isHB = isHBStr === 'true' ? true : isHBStr === 'false' ? false : null;

    return {
      code: parseJsString(script, 'fS_code') || code,
      name: parseJsString(script, 'fS_name') || fundListItem?.name || null,
      type: fundListItem?.type ?? null,
      company: firstString(
        safeParseJsString(script, 'jjglr'),
        safeParseJsString(script, 'fundCompany'),
        managerCompany(managers)
      ),
      manager: managerNames.length > 0 ? managerNames.join(',') : null,
      establishDate: firstString(safeParseJsString(script, 'foundDate'), safeParseJsString(script, 'clrq')),
      fundSize: firstString(
        safeParseJsString(script, 'fundScale'),
        latestScaleValue(safeParseJsJson<Record<string, unknown>>(script, 'Data_fluctuationScale', {}))
      ),
      riskLevel: firstString(safeParseJsString(script, 'riskLevel'), safeParseJsString(script, 'risklevel')),
      originalRate,
      currentRate,
      minSubscriptionAmount: minSubAmount,
      isHB: isHB,
    };
  }

  async screeningSnapshot(options: FundScreeningSnapshotOptions = {}): Promise<FundScreeningSnapshotDto> {
    const types = normalizeScreeningTypes(options.types);
    const pageSize = normalizePageSize(options.pageSize);
    const sort = options.sort || '1nzf';
    const seen = new Set<string>();
    const items: FundScreeningSnapshotItemDto[] = [];
    const failedPages: FundScreeningSnapshotDto['failedPages'] = [];

    for (const type of types) {
      let firstPage: FundRankingPage | null = null;
      try {
        firstPage = await fetchFundRankingPage(type, 1, pageSize, sort);
        appendUniqueFundItems(firstPage.items, seen, items);
      } catch (error) {
        failedPages.push({
          type,
          page: 1,
          error: error instanceof Error ? error.message : String(error),
        });
      }

      if (!firstPage) {
        continue;
      }

      const totalPages = Math.max(1, Math.ceil(firstPage.total / pageSize));
      const pages = Array.from({ length: Math.max(0, totalPages - 1) }, (_, idx) => idx + 2);
      for (const pageBatch of chunkArray(pages, 4)) {
        const results = await Promise.allSettled(
          pageBatch.map((page) => fetchFundRankingPage(type, page, pageSize, sort))
        );
        results.forEach((result, idx) => {
          const page = pageBatch[idx];
          if (result.status === 'fulfilled') {
            appendUniqueFundItems(result.value.items, seen, items);
          } else {
            failedPages.push({
              type,
              page,
              error: result.reason instanceof Error ? result.reason.message : String(result.reason),
            });
          }
        });
      }
    }

    return {
      items,
      failedPages,
      summary: {
        total: items.length,
        types,
        pageSize,
      },
    };
  }

  rankHistory(_code: string): Promise<FundRankHistoryDto> {
    return Promise.reject(new AppError('PROVIDER_UNAVAILABLE', 'EastMoney rankHistory is not implemented yet', 501));
  }

  dividends(_code: string): Promise<FundDividendListDto> {
    return Promise.reject(new AppError('PROVIDER_UNAVAILABLE', 'EastMoney dividends is not implemented yet', 501));
  }

  // -----------------------------------------------------------------------
  // New / improved parsers – match Backend fund_api.py FundDataCleaner
  // -----------------------------------------------------------------------

  async holdings(code: string): Promise<FundHoldingsDto> {
    const script = await this.fetchFundDetailScript(code);
    const reportDate = safeParseJsString(script, 'fundSharesPositionDate');

    // Parse stock codes from top-level variables:
    // var stockCodes = ["6005191","0008580",...];  — trailing digit is internal suffix
    // var stockCodesNew = ["1.600519","0.000858",...];  — 1.=SH, 0.=SZ
    const stockCodesRaw = parseJsArrayValue(script, 'stockCodes');
    const stockCodesNewRaw = parseJsArrayValue(script, 'stockCodesNew');

    // Build market map from stockCodesNew: "1.600519" → market=SH, cleanCode=600519
    const marketMap: Record<string, { market: string; cleanCode: string }> = {};
    for (const raw of stockCodesNewRaw) {
      const s = String(raw);
      const m = s.match(/^([01])\.(\d{5,6})/);
      if (m) {
        const mk = m[1] === '1' ? '上海' : '深圳';
        const cc = m[2];
        marketMap[cc] = { market: mk, cleanCode: cc };
      }
    }

    // Also build by original code: stockCodes[i] maps to stockCodesNew[i]
    const marketByOriginal: Record<string, { market: string; cleanCode: string }> = {};
    for (let i = 0; i < stockCodesRaw.length && i < stockCodesNewRaw.length; i++) {
      const orig = String(stockCodesRaw[i]);
      const s = String(stockCodesNewRaw[i]);
      const m = s.match(/^([01])\.(\d{5,6})/);
      if (m) {
        marketByOriginal[orig] = { market: m[1] === '1' ? '上海' : '深圳', cleanCode: m[2] };
      }
    }

    // Parse detail info: names, ratios, shares, market values
    const detail = safeParseJsJson<Record<string, unknown> | null>(script, 'Data_InverstPositionDetail', null);
    const detailMap: Record<string, Record<string, unknown>> = {};
    if (detail && typeof detail === 'object') {
      for (const [key, val] of Object.entries(detail)) {
        if (val && typeof val === 'object') {
          detailMap[key] = val as Record<string, unknown>;
        }
      }
    }

    const items: FundHoldingItemDto[] = stockCodesRaw.map((rawCode, idx) => {
      const originalCode = String(rawCode);
      const marketInfo = marketByOriginal[originalCode] || { market: null, cleanCode: normalizeStockCode(originalCode) };
      const detailInfo = detailMap[originalCode] || {};

      // Look up by clean code in marketMap
      let market = marketInfo.market;
      let cleanCode = marketInfo.cleanCode;
      if (!market && cleanCode) {
        const mm = marketMap[cleanCode];
        if (mm) { market = mm.market; cleanCode = mm.cleanCode; }
      }

      const name = toNullableString(detailInfo.name || detailInfo.stockName || detailInfo.stockGPName) || cleanCode;
      const ratio = toNullableNumber(detailInfo.zhanbijjzc || detailInfo.ratio || detailInfo.zjl);
      const shares = toNullableNumber(detailInfo.share || detailInfo.chicang);
      const marketValue = toNullableNumber(detailInfo.marketValue || detailInfo.marketvalue || detailInfo.shizhi);

      return {
        stockCode: cleanCode,
        stockName: name,
        market,
        symbol: market ? (market === '上海' ? `sh${cleanCode}` : `sz${cleanCode}`) : null,
        ratio: ratio !== null ? Number((ratio / 100).toFixed(4)) : (idx === 0 ? 0 : null),
        shares,
        marketValue,
      };
    });

    // Parse bond codes
    const bondCodesRaw = parseOptionalString(script, 'zqCodes') || '';
    const bondCodesNewRaw = parseOptionalString(script, 'zqCodesNew') || '';
    const bondCodes = bondCodesRaw ? bondCodesRaw.split(',').map((s) => s.trim()).filter(Boolean) : [];
    const bondCodesNew = bondCodesNewRaw ? bondCodesNewRaw.split(',').map((s) => s.trim()).filter(Boolean) : [];

    return { items, bondCodes, bondCodesNew, reportDate };
  }

  async managers(code: string): Promise<FundManagersDto> {
    const script = await this.fetchFundDetailScript(code);
    const rawManagers = safeParseJsJson<Record<string, unknown>[]>(script, 'Data_currentFundManager', []);

    const items: FundManagerDto[] = rawManagers.map((mgr) => ({
      id: toNullableString(mgr.id || mgr.ID || mgr.managerId),
      name: toNullableString(mgr.name || mgr.NAME || mgr.fname || mgr.managerName),
      photoUrl: toNullableString(mgr.pic || mgr.PIC || mgr.photo),
      starRating: toNullableNumber(mgr.star || mgr.STAR || mgr.starRating),
      workExperience: toNullableString(mgr.workTime || mgr.WORKTIME || mgr.workExperience),
      managedFundSize: toNullableString(mgr.fundSize || mgr.FUNDSIZE),
      startDate: toNullableString(mgr.startDate || mgr.accessionDate || mgr.RZRQ || mgr.rzrq),
      endDate: toNullableString(mgr.endDate || mgr.LEAVEDATE || mgr.lzrq),
      tenure: toNullableString(mgr.tenure || mgr.tenureDays || mgr.term),
      description: toNullableString(mgr.description || mgr.DESC || mgr.desc || mgr.profile),
      abilityAssessment: mgr.power ? (mgr.power as Record<string, unknown>) : null,
      performance: mgr.profit ? (mgr.profit as Record<string, unknown>) : null,
    }));

    return { items };
  }

  async assetAllocation(code: string): Promise<FundAssetAllocationDto> {
    const script = await this.fetchFundDetailScript(code);
    const alloc = safeParseJsJson<Record<string, unknown>>(script, 'Data_assetAllocation', {});

    const categories = Array.isArray(alloc.categories)
      ? (alloc.categories as string[])
      : [];
    const rawSeries = Array.isArray(alloc.series)
      ? (alloc.series as Record<string, unknown>[])
      : [];
    const series = rawSeries.map((s) => ({ ...s }));

    return { categories, series, date: null };
  }

  async performance(code: string): Promise<FundPerformanceDto> {
    const script = await this.fetchFundDetailScript(code);
    // Match Backend: syl_1n, syl_6y, syl_3y, syl_1y are top-level JS variables
    return {
      return1m: parseOptionalNumber(script, 'syl_1y'),
      return3m: parseOptionalNumber(script, 'syl_3y'),
      return6m: parseOptionalNumber(script, 'syl_6y'),
      return1y: parseOptionalNumber(script, 'syl_1n'),
      date: null,
    };
  }

  async performanceEvaluation(code: string): Promise<FundPerformanceEvaluationDto> {
    const script = await this.fetchFundDetailScript(code);
    const pe = safeParseJsJson<Record<string, unknown>>(script, 'Data_performanceEvaluation', {});
    return {
      avr: toNullableString(pe.avr ?? pe.AVR ?? null),
      categories: Array.isArray(pe.categories) ? (pe.categories as string[]) : [],
      data: Array.isArray(pe.data) ? (pe.data as number[]) : [],
      dsc: Array.isArray(pe.dsc) ? (pe.dsc as string[]) : [],
    };
  }

  async subscriptionRedemption(code: string): Promise<FundSubscriptionRedemptionDto> {
    const script = await this.fetchFundDetailScript(code);
    const bd = safeParseJsJson<Record<string, unknown>>(script, 'Data_buySedemption', {});

    const categories = Array.isArray(bd.categories)
      ? (bd.categories as string[])
      : [];
    const rawSeries = Array.isArray(bd.series)
      ? (bd.series as Record<string, unknown>[])
      : [];
    const series = rawSeries.map((s) => ({ ...s }));

    return { categories, series };
  }

  async holderStructure(code: string): Promise<FundHolderStructureDto> {
    const script = await this.fetchFundDetailScript(code);
    const hs = safeParseJsJson<Record<string, unknown>>(script, 'Data_holderStructure', {});

    const categories = Array.isArray(hs.categories)
      ? (hs.categories as string[])
      : [];
    const rawSeries = Array.isArray(hs.series)
      ? (hs.series as Record<string, unknown>[])
      : [];
    const series = rawSeries.map((s) => ({ ...s }));

    return { categories, series };
  }

  async sameTypeFunds(code: string): Promise<unknown[][]> {
    const script = await this.fetchFundDetailScript(code);
    // Use regex-based extraction instead of extractJsAssignment
    const raw = parseJsValueByRegex<unknown[][]>(script, 'swithSameType', []);
    if (!Array.isArray(raw)) return [];

    return raw.map((category: unknown) => {
      if (!Array.isArray(category)) return [];
      return category.map((fundStr: unknown) => {
        if (typeof fundStr !== 'string') return { code: '', name: '', returnRate: null };
        const parts = fundStr.split('_');
        return {
          code: parts[0] || '',
          name: parts[1] || '',
          returnRate: parts.length >= 3 ? toNullableNumber(parts[2]) : null,
        };
      });
    });
  }

  async scaleFluctuation(code: string): Promise<FundScaleFluctuationDto> {
    const script = await this.fetchFundDetailScript(code);
    const sf = safeParseJsJson<Record<string, unknown>>(script, 'Data_fluctuationScale', {});

    const categories = Array.isArray(sf.categories)
      ? (sf.categories as string[])
      : [];
    const rawSeries = Array.isArray(sf.series)
      ? (sf.series as Record<string, unknown>[])
      : [];
    const series = rawSeries.map((s) => ({ ...s }));

    return { categories, series };
  }

  async positionTrend(code: string): Promise<FundPositionTrendItemDto[]> {
    const script = await this.fetchFundDetailScript(code);
    // Data_fundSharesPositions = [[timestamp, percentage], [timestamp, percentage], ...]
    const raw = safeParseJsJson<unknown[]>(script, 'Data_fundSharesPositions', []);
    const items: FundPositionTrendItemDto[] = [];
    for (const entry of raw) {
      if (!Array.isArray(entry) || entry.length < 2) continue;
      const ts = Number(entry[0]);
      const pct = Number(entry[1]);
      items.push({
        date: ts ? formatChinaDate(ts) : '',
        positionPercentage: Number.isFinite(pct) ? pct : null,
      });
    }
    return items;
  }

  async totalReturnTrend(code: string): Promise<FundTotalReturnTrendDto> {
    const script = await this.fetchFundDetailScript(code);
    // Data_grandTotal is a top-level array of {name, data: [[ts, val], ...]}
    const raw = safeParseJsJson<Record<string, unknown>[]>(script, 'Data_grandTotal', []);
    const series = (Array.isArray(raw) ? raw : []).map((s) => ({ ...s }));
    return { series };
  }

  // -----------------------------------------------------------------------
  // Helpers
  // -----------------------------------------------------------------------

  private async fetchFundDetailScript(code: string): Promise<string> {
    return fetchText(`https://fund.eastmoney.com/pingzhongdata/${code}.js`);
  }
}
