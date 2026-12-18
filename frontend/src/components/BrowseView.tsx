"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, RotateCcw, SlidersHorizontal } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef } from "react";
import useSWR from "swr";
import useSWRInfinite from "swr/infinite";
import { useMe } from "@/lib/hooks";
import type { Movie } from "@/lib/types";
import { MovieGrid } from "./Section";

const PAGE = 24;

const SORTS = [
  { key: "popular", label: "Popular" },
  { key: "rating", label: "Top rated" },
  { key: "newest", label: "Newest" },
  { key: "trending", label: "Trending" },
  { key: "oldest", label: "Oldest" },
  { key: "title", label: "A–Z" },
];

const ERAS: { key: string; label: string; from?: number; to?: number }[] = [
  { key: "", label: "Any year" },
  { key: "2020s", label: "2020s", from: 2020 },
  { key: "2010s", label: "2010s", from: 2010, to: 2019 },
  { key: "2000s", label: "2000s", from: 2000, to: 2009 },
  { key: "1990s", label: "1990s", from: 1990, to: 1999 },
  { key: "1980s", label: "1980s", from: 1980, to: 1989 },
  { key: "older", label: "Before 1980", to: 1979 },
];

const RATINGS = [
  { key: "", label: "Any rating" },
  { key: "3.5", label: "3.5★ and up" },
  { key: "4", label: "4★ and up" },
];

type Filters = { genres: string[]; languages: { code: string; name: string; count: number }[]; sorts: string[]; years: number[] };

/** Sortable, filterable grid over the whole catalogue. `fixed` pins a genre or language (genre / language pages). */
export function BrowseView({ title, subtitle, fixed = {} }: { title: string; subtitle?: string; fixed?: { genre?: string; lang?: string; kind?: string } }) {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const kindParam = fixed.kind ?? params.get("kind") ?? "";
  const { data: filters } = useSWR<Filters>(kindParam === "tv" ? "/filters?kind=tv" : "/filters", { revalidateOnFocus: false });
  const { data: me } = useMe();

  const sort = params.get("sort") ?? "popular";
  const lang = fixed.lang ?? params.get("lang") ?? "";
  const genre = fixed.genre ?? params.get("genre") ?? "";
  const era = ERAS.find((e) => e.key === (params.get("era") ?? "")) ?? ERAS[0];
  const rating = params.get("rating") ?? "";
  const kind = fixed.kind ?? params.get("kind") ?? "";
  const prefer = me?.user.languages?.join(",") ?? "";

  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params.toString());
    if (v) next.set(k, v);
    else next.delete(k);
    const qs = next.toString(); // URLSearchParams.size is missing before Safari 17
    router.replace(`${pathname}${qs ? `?${qs}` : ""}`, { scroll: false });
  };
  const active = [!fixed.lang && lang, !fixed.genre && genre, era.key, rating, !fixed.kind && kind].filter(Boolean).length;

  const query = useMemo(() => {
    const q = new URLSearchParams({ sort, n: String(PAGE) });
    if (genre) q.set("genre", genre);
    if (lang) q.set("lang", lang);
    if (era.from) q.set("year_from", String(era.from));
    if (era.to) q.set("year_to", String(era.to));
    if (rating) q.set("min_rating", rating);
    if (prefer && !lang) q.set("prefer", prefer);
    if (kind) q.set("kind", kind);
    return q.toString();
  }, [sort, genre, lang, era, rating, prefer, kind]);

  const { data, size, setSize, isLoading, isValidating } = useSWRInfinite<{ items: Movie[] }>(
    (i, prev) => (prev && prev.items.length < PAGE ? null : `/browse?${query}&offset=${i * PAGE}`),
    { revalidateFirstPage: false },
  );
  const items = data?.flatMap((d) => d.items);
  const done = !!data && data[data.length - 1]?.items.length < PAGE;
  const sentinel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = sentinel.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => e.isIntersecting && !isValidating && !done && setSize((s) => s + 1), { rootMargin: "600px" });
    io.observe(el);
    return () => io.disconnect();
  }, [isValidating, done, setSize]);

  return (
    <div className="pt-20 md:pt-24">
      <div className="px-5 md:px-10">
        <h1 className="font-display text-3xl font-black uppercase md:text-5xl">{title}</h1>
        {subtitle && <p className="mt-2 text-sm text-fog">{subtitle}</p>}
      </div>

      <div className="sticky top-16 z-30 mt-4 bg-ink/90 py-3 backdrop-blur-xl md:top-[72px]">
        <div role="tablist" aria-label="Sort" className="no-scrollbar flex gap-2 overflow-x-auto px-5 md:px-10">
          {SORTS.map((s) => (
            <button key={s.key} role="tab" aria-selected={sort === s.key} onClick={() => set("sort", s.key === "popular" ? "" : s.key)} className="relative shrink-0 rounded-full px-4 py-2 text-xs font-bold">
              {sort === s.key && <motion.span layoutId="sort-pill" className="absolute inset-0 rounded-full bg-white" transition={{ type: "spring", damping: 28, stiffness: 380 }} />}
              <span className={`relative ${sort === s.key ? "text-black" : "text-white/70"}`}>{s.label}</span>
            </button>
          ))}
        </div>
        <div className="no-scrollbar mt-2.5 flex items-center gap-2 overflow-x-auto px-5 md:px-10">
          <SlidersHorizontal className="h-4 w-4 shrink-0 text-fog" />
          {!fixed.kind && (
            <Pick label="Movies" value={kind} onChange={(v) => set("kind", v)} options={[{ key: "", label: "Movies" }, { key: "tv", label: "Series" }]} />
          )}
          {!fixed.lang && (
            <Pick label="Language" value={lang} onChange={(v) => set("lang", v)} options={[{ key: "", label: "All languages" }, ...(filters?.languages ?? []).map((l) => ({ key: l.code, label: l.name }))]} />
          )}
          {!fixed.genre && (
            <Pick label="Genre" value={genre} onChange={(v) => set("genre", v)} options={[{ key: "", label: "All genres" }, ...(filters?.genres ?? []).map((g) => ({ key: g, label: g }))]} />
          )}
          <Pick label="Era" value={era.key} onChange={(v) => set("era", v)} options={ERAS} />
          <Pick label="Rating" value={rating} onChange={(v) => set("rating", v)} options={RATINGS} />
          <AnimatePresence>
            {active > 0 && (
              <motion.button
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8 }}
                onClick={() => router.replace(sort === "popular" ? pathname : `${pathname}?sort=${sort}`, { scroll: false })}
                className="flex shrink-0 items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold text-fog hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reset
              </motion.button>
            )}
          </AnimatePresence>
        </div>
      </div>

      <div className="mt-4">
        <MovieGrid items={items} loading={isLoading && !items} />
        {items && items.length === 0 && (
          <div className="px-5 py-16 text-center text-fog md:px-10">
            Nothing matches these filters.{" "}
            <button onClick={() => router.replace(pathname, { scroll: false })} className="font-semibold text-white underline underline-offset-4">
              Clear filters
            </button>
          </div>
        )}
      </div>
      <div ref={sentinel} className="h-10" />
      {isValidating && size > 1 && !done && <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-white/20 border-t-white" />}
    </div>
  );
}

function Pick({ label, value, options, onChange }: { label: string; value: string; options: { key: string; label: string }[]; onChange: (v: string) => void }) {
  const on = !!value;
  const current = options.find((o) => o.key === value)?.label ?? label;
  return (
    <label className={`relative flex shrink-0 items-center gap-1 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${on ? "border-white bg-white text-black" : "border-line-2 bg-white/[0.04] text-white/80"}`}>
      <span>{on ? current : label}</span>
      <ChevronDown className="h-3.5 w-3.5" />
      {/* the native picker: wheel on iOS, sheet on Android */}
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} className="absolute inset-0 cursor-pointer opacity-0">
        {options.map((o) => (
          <option key={o.key} value={o.key}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}
