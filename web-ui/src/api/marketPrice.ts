import { http } from '@/lib/http'

export interface MarketPriceSample {
  title: string
  href?: string
  price: number
  date?: string
  platform?: string
}

export interface MarketPriceResult {
  query?: string
  brand?: string
  recent_price?: number | null
  low_price?: number | null
  recent_date?: string
  low_date?: string
  samples?: MarketPriceSample[]
  matched_by?: 'brand' | 'model' | 'keyword' | 'loose'
  updated_at?: number
  cached?: boolean
  stale?: boolean
  pending?: boolean
  error?: string
  skipped?: string
}

export interface MarketPriceQuery {
  key: string
  query: string
  brand?: string
}

export type MarketPriceMode = 'cache' | 'refresh'

export async function lookupMarketPrices(
  items: MarketPriceQuery[],
  options: { force?: boolean; mode?: MarketPriceMode } = {},
): Promise<Record<string, MarketPriceResult>> {
  if (items.length === 0) return {}
  const data = await http('/api/market-price/lookup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      items,
      force: options.force === true,
      mode: options.mode || 'cache',
    }),
  })
  return (data?.results || {}) as Record<string, MarketPriceResult>
}
