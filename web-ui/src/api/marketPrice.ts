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
  matched_by?: 'brand' | 'keyword' | 'loose'
  updated_at?: number
  cached?: boolean
  error?: string
  skipped?: string
}

export interface MarketPriceQuery {
  key: string
  query: string
  brand?: string
}

export async function lookupMarketPrices(
  items: MarketPriceQuery[],
  force = false,
): Promise<Record<string, MarketPriceResult>> {
  if (items.length === 0) return {}
  const data = await http('/api/market-price/lookup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ items, force }),
  })
  return (data?.results || {}) as Record<string, MarketPriceResult>
}
