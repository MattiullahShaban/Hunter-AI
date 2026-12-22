"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AnalyzedProduct,
  Category,
  HuntDetail,
  excelUrl,
  getCategories,
  getHunt,
  startHunt,
} from "@/lib/api";

function money(value: number | null, currency: string | null) {
  if (value == null) return "—";
  const cur = currency || "";
  return `${cur ? cur + " " : ""}${value.toLocaleString(undefined, {
    maximumFractionDigits: 2,
  })}`;
}

function SourceBadges({ hunt }: { hunt: HuntDetail }) {
  const all = [...hunt.marketplace_sources, ...hunt.social_sources];
  if (!all.length) return null;
  return (
    <div className="mt-6 flex flex-wrap gap-2">
      {all.map((s) => (
        <span
          key={`${s.source}-${s.ok}`}
          className={`text-xs font-medium px-3 py-1 border ${
            s.ok
              ? "border-[var(--moss)] text-[var(--forest)] bg-[rgba(82,183,136,0.12)]"
              : "border-red-300 text-red-800 bg-red-50"
          }`}
          title={s.error || undefined}
        >
          {s.source}: {s.ok ? `${s.item_count} items` : "failed"}
        </span>
      ))}
    </div>
  );
}

function ResultsTable({ products }: { products: AnalyzedProduct[] }) {
  if (!products.length) {
    return (
      <p className="text-[var(--forest)]/70 mt-8">
        No ranked products yet. Sources may still be warming up or credentials may be missing.
      </p>
    );
  }

  return (
    <div className="mt-8 overflow-x-auto border border-[var(--line)] bg-white/70 backdrop-blur-sm">
      <table className="min-w-full text-sm">
        <thead className="bg-[var(--forest)] text-white text-left">
          <tr>
            <th className="px-4 py-3 font-medium">#</th>
            <th className="px-4 py-3 font-medium">Product</th>
            <th className="px-4 py-3 font-medium">Score</th>
            <th className="px-4 py-3 font-medium">Market Price</th>
            <th className="px-4 py-3 font-medium">Sold / 30d</th>
            <th className="px-4 py-3 font-medium">Social</th>
            <th className="px-4 py-3 font-medium">WTP Avg</th>
            <th className="px-4 py-3 font-medium">Recommendation</th>
          </tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={`${p.rank}-${p.product_name}`} className="border-t border-[var(--line)] align-top">
              <td className="px-4 py-3 score-pill">{p.rank}</td>
              <td className="px-4 py-3 max-w-xs">
                <div className="font-medium text-[var(--ink)]">{p.product_name}</div>
                <div className="text-xs text-[var(--forest)]/70 mt-1">
                  {p.marketplace_sources.join(", ")}
                  {p.social_sources.length ? ` · ${p.social_sources.join(", ")}` : ""}
                </div>
              </td>
              <td className="px-4 py-3">
                <span className="score-pill inline-block min-w-12 text-center font-semibold text-[var(--forest)]">
                  {p.opportunity_score}
                </span>
              </td>
              <td className="px-4 py-3 whitespace-nowrap">
                {money(p.avg_marketplace_price, p.currency)}
              </td>
              <td className="px-4 py-3">{p.estimated_sold_30d ?? "—"}</td>
              <td className="px-4 py-3">
                {p.social_mentions_30d} mentions
                <div className="text-xs opacity-70">{p.social_engagement} eng.</div>
              </td>
              <td className="px-4 py-3 whitespace-nowrap">
                {money(p.willingness_to_pay_avg, p.currency)}
              </td>
              <td className="px-4 py-3 max-w-sm text-[var(--ink)]/85">{p.recommendation}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function HomePage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [category, setCategory] = useState("electronics");
  const [customQuery, setCustomQuery] = useState("");
  const [hunt, setHunt] = useState<HuntDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getCategories()
      .then((cats) => {
        setCategories(cats);
        if (cats[0]) setCategory(cats[0].id);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!hunt || (hunt.status !== "pending" && hunt.status !== "running")) return;
    const timer = setInterval(async () => {
      try {
        const latest = await getHunt(hunt.id);
        setHunt(latest);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Polling failed");
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [hunt]);

  const selected = useMemo(
    () => categories.find((c) => c.id === category),
    [categories, category],
  );

  async function onLaunch() {
    setError(null);
    setLoading(true);
    setHunt(null);
    try {
      const created = await startHunt(category, customQuery.trim() || undefined);
      setHunt(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start hunt");
    } finally {
      setLoading(false);
    }
  }

  const busy = loading || hunt?.status === "pending" || hunt?.status === "running";

  return (
    <main className="hero-grid min-h-screen">
      <div className="mx-auto max-w-6xl px-6 pt-14 pb-8">
        <p className="text-sm font-semibold tracking-[0.22em] uppercase text-[var(--moss)]">
          Pakistan product hunting
        </p>
        <h1 className="brand-mark mt-3 text-5xl md:text-7xl font-extrabold text-[var(--ink)] leading-[0.95]">
          Hunter AI
        </h1>
        <p className="mt-5 max-w-xl text-lg text-[var(--forest)]/90">
          Built for Pakistan sellers. Daraz + PriceOye for prices, Google News + YouTube for
          demand — then ranked opportunities and Excel export.
        </p>

        <div className="mt-10 flex flex-col gap-4 md:flex-row md:items-end">
          <label className="flex-1">
            <span className="block text-sm font-semibold text-[var(--forest)] mb-2">Category</span>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full border border-[var(--line)] bg-white/80 px-4 py-3 text-[var(--ink)] outline-none focus:border-[var(--moss)]"
              disabled={busy}
            >
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
            </select>
          </label>
          <label className="flex-[1.4]">
            <span className="block text-sm font-semibold text-[var(--forest)] mb-2">
              Optional focus query
            </span>
            <input
              value={customQuery}
              onChange={(e) => setCustomQuery(e.target.value)}
              placeholder={selected?.default_query || "e.g. wireless earbuds"}
              className="w-full border border-[var(--line)] bg-white/80 px-4 py-3 text-[var(--ink)] outline-none focus:border-[var(--moss)]"
              disabled={busy}
            />
          </label>
          <button
            type="button"
            onClick={onLaunch}
            disabled={busy || !category}
            className="px-8 py-3 bg-[var(--ink)] text-[var(--leaf)] font-semibold tracking-wide hover:bg-[var(--forest)] disabled:opacity-50 transition-colors"
          >
            {busy ? "Hunting…" : "Launch hunt"}
          </button>
        </div>

        {error && (
          <p className="mt-4 text-sm text-red-800 bg-red-50 border border-red-200 px-4 py-3">
            {error}
          </p>
        )}

        {hunt && (
          <section className="mt-12">
            <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4">
              <div>
                <h2 className="brand-mark text-3xl font-bold text-[var(--ink)]">Hunt results</h2>
                <p className="mt-2 text-[var(--forest)]/80">
                  Status: <strong>{hunt.status}</strong>
                  {hunt.product_count ? ` · ${hunt.product_count} ranked products` : ""}
                </p>
                {hunt.error && (
                  <p className="mt-2 text-sm text-red-800">{hunt.error}</p>
                )}
              </div>
              {hunt.status === "completed" && (
                <a
                  href={excelUrl(hunt.id)}
                  className="inline-flex items-center justify-center px-6 py-3 bg-[var(--signal)] text-[var(--ink)] font-semibold hover:brightness-105"
                >
                  Download Excel
                </a>
              )}
            </div>
            <SourceBadges hunt={hunt} />
            {hunt.status === "completed" && <ResultsTable products={hunt.products} />}
            {(hunt.status === "pending" || hunt.status === "running") && (
              <p className="mt-8 text-[var(--forest)] animate-pulse">
                Marketplace bot, social bot, and analyzer are working on live data…
              </p>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
