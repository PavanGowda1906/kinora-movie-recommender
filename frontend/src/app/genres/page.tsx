"use client";

import { motion } from "framer-motion";
import Link from "next/link";
import useSWR from "swr";

const HUES: Record<string, string> = {
  Action: "#ef4444", Adventure: "#f97316", Animation: "#eab308", Children: "#84cc16", Comedy: "#facc15", Crime: "#64748b",
  Documentary: "#14b8a6", Drama: "#8b5cf6", Fantasy: "#a855f7", "Film-Noir": "#334155", Horror: "#991b1b", IMAX: "#0ea5e9",
  Musical: "#ec4899", Mystery: "#6366f1", Romance: "#f43f5e", "Sci-Fi": "#06b6d4", Thriller: "#dc2626", War: "#78716c", Western: "#b45309",
};

export default function GenresPage() {
  const { data } = useSWR<{ genres: { name: string; count: number }[] }>("/genres");
  const { data: langs } = useSWR<{ languages: { code: string; name: string; count: number }[] }>("/filters");
  return (
    <div className="px-5 pt-20 md:px-10 md:pt-24">
      <h1 className="font-display text-3xl font-black uppercase md:text-5xl">Browse</h1>
      <Link
        href="/browse/all"
        className="mt-6 flex items-center justify-between rounded-2xl border border-line-2 bg-gradient-to-r from-brand/25 to-transparent px-5 py-4 transition active:scale-[0.98]"
      >
        <span>
          <span className="block text-lg font-bold">All movies &amp; series</span>
          <span className="text-xs text-white/70">Sort and filter by language, genre, era and rating</span>
        </span>
        <span className="text-2xl">→</span>
      </Link>
      {langs && langs.languages.length > 0 && (
        <>
          <h2 className="mt-8 text-xs font-bold uppercase tracking-[0.2em] text-fog">Languages</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {langs.languages.map((l) => (
              <Link key={l.code} href={`/browse/lang_${l.code}`} className="rounded-full border border-line-2 bg-white/[0.04] px-3.5 py-1.5 text-sm transition hover:bg-white/10">
                {l.name} <span className="text-fog">{l.count.toLocaleString()}</span>
              </Link>
            ))}
          </div>
        </>
      )}
      <h2 className="mt-8 text-xs font-bold uppercase tracking-[0.2em] text-fog">Genres</h2>
      <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
        {!data && Array.from({ length: 12 }).map((_, i) => <div key={i} className="skeleton h-28 rounded-2xl" />)}
        {data?.genres.map((g, i) => (
          <motion.div key={g.name} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}>
            <Link
              href={`/genres/${encodeURIComponent(g.name)}`}
              className="group grain relative block h-28 overflow-hidden rounded-2xl p-4 ring-1 ring-white/10 transition active:scale-[0.97]"
              style={{ background: `linear-gradient(135deg, ${HUES[g.name] ?? "#444"}cc, #0b0b0d 120%)` }}
            >
              <div className="absolute -bottom-6 -right-4 font-display text-7xl font-black text-white/10 transition-transform duration-700 group-hover:scale-125">{g.name[0]}</div>
              <div className="relative text-lg font-bold">{g.name}</div>
              <div className="relative text-xs text-white/70">{g.count.toLocaleString()} titles</div>
            </Link>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
