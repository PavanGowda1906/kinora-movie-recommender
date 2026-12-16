"use client";

import { motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import useSWRInfinite from "swr/infinite";
import type { Movie } from "@/lib/types";
import { MovieGrid } from "./Section";

const PAGE = 24;
const TABS = [
  { key: "popular", label: "Popular" },
  { key: "top_rated", label: "Top rated" },
  { key: "trending", label: "Trending" },
  { key: "hidden_gems", label: "Hidden gems" },
];

export function InfiniteList({ title, list: initial, genre, showTabs = false }: { title: string; list: string; genre?: string; showTabs?: boolean }) {
  const [list, setList] = useState(initial);
  const { data, size, setSize, isLoading, isValidating } = useSWRInfinite<{ items: Movie[] }>(
    (i, prev) => (prev && prev.items.length < PAGE ? null : `/lists/${list}?n=${PAGE}&offset=${i * PAGE}${genre ? `&genre=${encodeURIComponent(genre)}` : ""}`),
  );
  const items = data?.flatMap((d) => d.items);
  const done = data && data[data.length - 1]?.items.length < PAGE;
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
        {showTabs && (
          <div className="no-scrollbar -mx-1 mt-5 flex gap-2 overflow-x-auto px-1">
            {TABS.map((t) => (
              <button key={t.key} onClick={() => setList(t.key)} className="relative shrink-0 rounded-full px-4 py-2 text-xs font-bold">
                {list === t.key && <motion.span layoutId="list-pill" className="absolute inset-0 rounded-full bg-white" />}
                <span className={`relative ${list === t.key ? "text-black" : "text-white/70"}`}>{t.label}</span>
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="mt-6">
        <MovieGrid items={items} loading={isLoading && !items} />
        {items && items.length === 0 && <p className="px-5 text-fog md:px-10">Nothing here yet.</p>}
      </div>
      <div ref={sentinel} className="h-10" />
      {isValidating && size > 1 && !done && <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-white/20 border-t-white" />}
    </div>
  );
}
