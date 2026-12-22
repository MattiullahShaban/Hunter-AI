const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export type Category = {
  id: string;
  label: string;
  default_query: string;
};

export type SourceResult = {
  source: string;
  ok: boolean;
  error?: string | null;
  item_count: number;
};

export type AnalyzedProduct = {
  rank: number;
  product_name: string;
  category: string;
  marketplace_sources: string[];
  social_sources: string[];
  avg_marketplace_price: number | null;
  min_marketplace_price: number | null;
  max_marketplace_price: number | null;
  currency: string | null;
  estimated_sold_30d: number | null;
  social_mentions_30d: number;
  social_engagement: number;
  willingness_to_pay_avg: number | null;
  opportunity_score: number;
  recommendation: string;
  product_urls: string[];
};

export type HuntDetail = {
  id: string;
  category: string;
  status: "pending" | "running" | "completed" | "failed";
  created_at: string;
  completed_at?: string | null;
  error?: string | null;
  marketplace_sources: SourceResult[];
  social_sources: SourceResult[];
  product_count: number;
  products: AnalyzedProduct[];
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export function getCategories() {
  return request<Category[]>("/api/categories");
}

export function startHunt(category: string, custom_query?: string) {
  return request<Omit<HuntDetail, "products"> & { products?: AnalyzedProduct[] }>(
    "/api/hunts",
    {
      method: "POST",
      body: JSON.stringify({ category, custom_query: custom_query || null }),
    },
  ).then((h) => ({ ...h, products: h.products ?? [] }));
}

export function getHunt(id: string) {
  return request<HuntDetail>(`/api/hunts/${id}`);
}

export function excelUrl(id: string) {
  return `${API_URL}/api/hunts/${id}/excel`;
}
