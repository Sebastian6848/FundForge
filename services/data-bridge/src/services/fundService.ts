import { toServiceResult } from '../core/response.js';
import { isDateLike, normalizeDate } from '../cleaning/dates.js';
import { cacheThrough, ttl } from '../core/cache.js';
import { AppError, assertCode } from '../core/errors.js';
import { ProviderChain } from '../core/providerChain.js';
import type { ServiceResult } from '../types/common.js';
import type {
  FundDetailDto,
  FundDividendListDto,
  FundBasicDto,
  FundEstimateBatchDto,
  FundEstimateDto,
  FundNavHistoryDto,
  FundRankHistoryDto,
  FundSearchResultDto,
} from '../types/fund.js';
import { EastMoneyFundProvider } from '../providers/eastmoney/index.js';
import { StockSdkFundProvider } from '../providers/stock-sdk/index.js';
import type { FundNavHistoryOptions, FundProvider } from '../providers/types.js';

interface DateRange {
  startDate?: string;
  endDate?: string;
}

const stockSdkFundProvider = new StockSdkFundProvider();
const eastMoneyFundProvider = new EastMoneyFundProvider();

export async function getFundEstimate(code: string): Promise<ServiceResult<FundEstimateDto>> {
  const fundCode = assertFundCode(code);
  const chain = new ProviderChain<FundProvider>([stockSdkFundProvider, eastMoneyFundProvider]);
  const result = await cacheThrough(`fund:estimate:${fundCode}`, ttl.fundEstimate, () =>
    chain.run('fund.estimate', (provider) => provider.estimate(fundCode))
  );

  return toServiceResult(result);
}

export async function getFundEstimates(codesValue: string | undefined): Promise<ServiceResult<FundEstimateBatchDto>> {
  const codes = parseFundCodes(codesValue);
  const results = await Promise.all(
    codes.map(async (code) => {
      try {
        const result = await getFundEstimate(code);
        return {
          code,
          success: true as const,
          data: result.data,
          provider: result.provider,
          fallback: result.fallback,
          cached: result.cached,
          stale: result.stale,
          updatedAt: result.updatedAt.toISOString(),
        };
      } catch (error) {
        const appError = error instanceof AppError ? error : new AppError('INTERNAL_ERROR', 'Fund estimate failed', 500);
        return {
          code,
          success: false as const,
          error: {
            code: appError.code,
            message: appError.message,
            detail: appError.detail,
          },
        };
      }
    })
  );

  const successItems = results.filter((item) => item.success);
  const failedItems = results.filter((item) => !item.success);
  return {
    data: {
      items: successItems,
      failed: failedItems,
      summary: {
        total: results.length,
        success: successItems.length,
        failed: failedItems.length,
      },
    },
    provider: 'mixed',
    fallback: successItems.some((item) => item.fallback),
    cached: successItems.length > 0 && successItems.every((item) => item.cached),
    stale: successItems.some((item) => item.stale),
    updatedAt: new Date(),
  };
}

export async function searchFunds(keyword: string | undefined): Promise<ServiceResult<FundSearchResultDto>> {
  const q = String(keyword ?? '').trim();
  if (!q) {
    throw new AppError('INVALID_ARGUMENT', 'q query is required', 400, { q: keyword });
  }

  const chain = new ProviderChain<FundProvider>([eastMoneyFundProvider]);
  const result = await cacheThrough(`fund:search:${q}`, ttl.fundSearch, () =>
    chain.run('fund.search', (provider) => {
      if (!provider.search) {
        throw new AppError('PROVIDER_UNAVAILABLE', `${provider.name} does not implement fund search`, 501);
      }
      return provider.search(q);
    })
  );

  return toServiceResult(result);
}

export async function getFundBasic(code: string): Promise<ServiceResult<FundBasicDto>> {
  const fundCode = assertFundCode(code);
  const chain = new ProviderChain<FundProvider>([eastMoneyFundProvider]);
  const result = await cacheThrough(`fund:basic:${fundCode}`, ttl.fundBasic, () =>
    chain.run('fund.basic', (provider) => {
      if (!provider.basic) {
        throw new AppError('PROVIDER_UNAVAILABLE', `${provider.name} does not implement fund basic`, 501);
      }
      return provider.basic(fundCode);
    })
  );

  return toServiceResult(result);
}

export async function getFundNavHistory(
  code: string,
  range: DateRange
): Promise<ServiceResult<FundNavHistoryDto>> {
  const fundCode = assertFundCode(code);
  assertDateRange(range);
  const options = normalizeDateRange(range);
  const key = `fund:nav-history:${fundCode}:${options.startDate ?? ''}:${options.endDate ?? ''}`;
  const chain = new ProviderChain<FundProvider>([stockSdkFundProvider, eastMoneyFundProvider]);
  const result = await cacheThrough(key, ttl.fundNavHistory, () =>
    chain.run('fund.navHistory', (provider) => provider.navHistory(fundCode, options))
  );

  return toServiceResult(result);
}

export async function getFundRankHistory(code: string): Promise<ServiceResult<FundRankHistoryDto>> {
  const fundCode = assertFundCode(code);
  const chain = new ProviderChain<FundProvider>([stockSdkFundProvider]);
  const result = await cacheThrough(`fund:rank-history:${fundCode}`, ttl.fundRankHistory, () =>
    chain.run('fund.rankHistory', (provider) => provider.rankHistory(fundCode))
  );

  return toServiceResult(result);
}

const DIVIDENDS_TIMEOUT_MS = 15000; // 15s – stock-sdk dividends can be slow

export async function getFundDividends(code: string): Promise<ServiceResult<FundDividendListDto>> {
  const fundCode = assertFundCode(code);
  try {
    const chain = new ProviderChain<FundProvider>([stockSdkFundProvider]);
    const result = await cacheThrough(`fund:dividends:${fundCode}`, ttl.fundDividends, () =>
      withTimeout(
        chain.run('fund.dividends', (provider) => provider.dividends(fundCode)),
        DIVIDENDS_TIMEOUT_MS,
        `fund.dividends(${fundCode})`
      )
    );

    return toServiceResult(result);
  } catch (error) {
    // Return graceful empty result instead of crashing
    return {
      data: { items: [], totalPages: 0, pageSize: 0, currentPage: 0 },
      provider: 'none',
      fallback: true,
      cached: false,
      stale: false,
      updatedAt: new Date(),
    };
  }
}

function assertFundCode(value: string | undefined): string {
  const code = assertCode(value, 'code');
  if (!/^\d{6}$/.test(code)) {
    throw new AppError('INVALID_ARGUMENT', 'Fund code must be a 6-digit code', 400, { code: value });
  }
  return code;
}

function parseFundCodes(value: string | undefined): string[] {
  const rawCodes = String(value ?? '')
    .split(',')
    .map((code) => code.trim())
    .filter(Boolean);

  if (rawCodes.length === 0) {
    throw new AppError('INVALID_ARGUMENT', 'codes query is required', 400, { codes: value });
  }

  const seen = new Set<string>();
  const codes: string[] = [];
  for (const rawCode of rawCodes) {
    const code = assertFundCode(rawCode);
    if (!seen.has(code)) {
      seen.add(code);
      codes.push(code);
    }
  }
  return codes;
}

function assertDateRange({ startDate, endDate }: DateRange): void {
  if (startDate && !isDateLike(startDate)) {
    throw new AppError('INVALID_ARGUMENT', 'startDate must be YYYY-MM-DD or YYYYMMDD', 400, { startDate });
  }
  if (endDate && !isDateLike(endDate)) {
    throw new AppError('INVALID_ARGUMENT', 'endDate must be YYYY-MM-DD or YYYYMMDD', 400, { endDate });
  }
}

function normalizeDateRange(range: DateRange): FundNavHistoryOptions {
  return {
    startDate: range.startDate ? normalizeDate(range.startDate) : undefined,
    endDate: range.endDate ? normalizeDate(range.endDate) : undefined,
  };
}

const DETAIL_SECTION_TIMEOUT_MS = 12000; // 12s per section – enough for slow providers

function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  let timer: ReturnType<typeof setTimeout>;
  return Promise.race([
    promise,
    new Promise<T>((_, reject) => {
      timer = setTimeout(() => reject(new AppError('PROVIDER_TIMEOUT', `${label} timed out after ${ms}ms`, 504)), ms);
    }),
  ]).finally(() => clearTimeout(timer));
}

export async function getFundDetail(code: string): Promise<ServiceResult<FundDetailDto>> {
  const fundCode = assertFundCode(code);

  const loaders: Record<string, (code: string) => Promise<ServiceResult<unknown>>> = {
    basic: getFundBasic,
    estimate: getFundEstimate,
    navHistory: code => getFundNavHistory(code, {}),
    rankHistory: getFundRankHistory,
    dividends: getFundDividends,
    holdings: getFundHoldings,
    assetAllocation: getFundAssetAllocation,
    managers: getFundManagers,
    performance: getFundPerformance,
    performanceEvaluation: getFundPerformanceEvaluation,
    subscriptionRedemption: getFundSubscriptionRedemption,
    holderStructure: getFundHolderStructure,
    sameTypeFunds: getFundSameTypeFunds,
    scaleFluctuation: getFundScaleFluctuation,
    positionTrend: getFundPositionTrend,
    totalReturnTrend: getFundTotalReturnTrend,
  };
  const entries = Object.entries(loaders);
  const results = await Promise.allSettled(entries.map(([section, load]) =>
    withTimeout(load(fundCode), DETAIL_SECTION_TIMEOUT_MS, 'fund.' + section + '(' + fundCode + ')')
  ));

  const sections: FundDetailDto['sections'] = {} as FundDetailDto['sections'];
  const failedSections: string[] = [];
  const providers: string[] = [];

  for (const [index, r] of results.entries()) {
    const [section] = entries[index];
    if (r.status === 'fulfilled') {
      const result = r.value;
      (sections as Record<string, unknown>)[section] = {
        data: result.data,
        provider: result.provider,
        fallback: result.fallback,
        cached: result.cached,
        updatedAt: result.updatedAt.toISOString(),
      };
      providers.push(result.provider);
    } else {
      failedSections.push(section);
      (sections as Record<string, unknown>)[section] = {
        data: null,
        provider: null,
        fallback: false,
        cached: false,
        updatedAt: null,
        error: {
          code: 'SECTION_FAILED',
          message: r.reason instanceof Error ? r.reason.message : String(r.reason),
        },
      };
    }
  }

  return {
    data: {
      code: fundCode,
      sections,
      failedSections,
      provider: failedSections.length === 0
        ? (new Set(providers).size === 1 ? providers[0] : 'mixed')
        : 'mixed',
      updatedAt: new Date().toISOString(),
    },
    provider: failedSections.length === 0
      ? (new Set(providers).size === 1 ? providers[0] : 'mixed')
      : 'mixed',
    fallback: providers.some((p) => p === 'eastmoney'),
    cached: false,
    stale: false,
    updatedAt: new Date(),
  };
}

// These sections all read the EastMoney detail document and share the same TTL.
function eastMoneySection<T>(name: string, read: (provider: EastMoneyFundProvider, code: string) => Promise<T>) {
  const chain = new ProviderChain([eastMoneyFundProvider]);
  return async (code: string): Promise<ServiceResult<T>> => {
    const fundCode = assertFundCode(code);
    const result = await cacheThrough('fund:' + name + ':' + fundCode, ttl.fundBasic, () =>
      chain.run('fund.' + name, provider => read(provider, fundCode))
    );
    return toServiceResult(result);
  };
}

export const getFundHoldings = eastMoneySection('holdings', (provider, code) => provider.holdings(code));
export const getFundAssetAllocation = eastMoneySection('assetAllocation', (provider, code) => provider.assetAllocation(code));
export const getFundManagers = eastMoneySection('managers', (provider, code) => provider.managers(code));
const getFundPerformance = eastMoneySection('performance', (provider, code) => provider.performance(code));
const getFundPerformanceEvaluation = eastMoneySection('performanceEvaluation', (provider, code) => provider.performanceEvaluation(code));
const getFundSubscriptionRedemption = eastMoneySection('subscriptionRedemption', (provider, code) => provider.subscriptionRedemption(code));
const getFundHolderStructure = eastMoneySection('holderStructure', (provider, code) => provider.holderStructure(code));
const getFundSameTypeFunds = eastMoneySection('sameTypeFunds', (provider, code) => provider.sameTypeFunds(code));
const getFundScaleFluctuation = eastMoneySection('scaleFluctuation', (provider, code) => provider.scaleFluctuation(code));
const getFundPositionTrend = eastMoneySection('positionTrend', (provider, code) => provider.positionTrend(code));
const getFundTotalReturnTrend = eastMoneySection('totalReturnTrend', (provider, code) => provider.totalReturnTrend(code));
