"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Brain, Info, Sparkles, Users } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import useSWR from "swr";
import { PosterImage } from "@/components/Poster";
import { useMe } from "@/lib/hooks";
import { pct } from "@/lib/rating";
import type { Language, Movie, Recs } from "@/lib/types";

const MODELS = [
  { key: "hybrid", label: "Hybrid AI" },
  { key: "content", label: "Content" },
  { key: "item_cf", label: "Item CF" },
  { key: "user_cf", label: "User CF" },
  { key: "svd", label: "SVD" },
];

export default function ForYouPage() {
  const { data: me } = useMe();
  const [model, setModel] = useState("hybrid");
  const [alpha, setAlpha] = useState<number | null>(null);
  const [debounced, setDebounced] = useState<number | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(alpha), 220);
    return () => clearTimeout(t);
  }, [alpha]);

  const [filter, setFilter] = useState("all");
  const { data: langData } = useSWR<{ languages: Language[] }>("/languages");
  const filters = [{ key: "all", label: "Movies" }, { key: "tv", label: "Series" }, { key: "new", label: "New releases" },
    ...(langData?.languages ?? []).map((l) => ({ key: l.code, label: l.name }))];
  const filterQ = filter === "all" ? "" : filter === "new" ? "&new=1" : filter === "tv" ? "&kind=tv" : `&lang=${filter}`;
  const key = `/recommendations?n=30&model=${model}${debounced != null ? `&alpha=${debounced}` : ""}${filterQ}`;
  const { data, isLoading } = useSWR<Recs>(key);
  const a = alpha ?? data?.alpha_effective ?? data?.alpha ?? 0.4;
  const adapted = alpha == null && data?.alpha_effective != null && Math.abs(data.alpha_effective - data.alpha) > 0.005;
  const cold = data?.mode === "cold_start";

  return (
    <div className="pt-20 md:pt-24">
      <div className="px-5 md:px-10">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.2em] text-brand-2">
          <Sparkles className="h-4 w-4" /> Personalised
        </motion.div>
        <h1 className="mt-2 font-display text-3xl font-black uppercase leading-none md:text-5xl">
          For <span className="text-gradient">{me?.user.name && me.user.kind === "google" ? me.user.name.split(" ")[0] : "you"}</span>
        </h1>
        <p className="mt-3 max-w-xl text-sm text-fog">
          {cold
            ? "You haven't rated anything yet, so these are crowd favourites shaped by your genres. Rate a few films to unlock true AI picks."
            : `Built from your ${data?.n_ratings ?? "…"} verdicts by blending what movies are about with what people like you enjoyed.`}
        </p>

        {!cold && (
          <div className="mt-6 rounded-3xl border border-line bg-ink-2 p-5 md:max-w-2xl">
            <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1">
              {MODELS.map((m) => (
                <button key={m.key} onClick={() => setModel(m.key)} className="relative shrink-0 rounded-full px-4 py-2 text-xs font-bold transition">
                  {model === m.key && <motion.span layoutId="model-pill" className="absolute inset-0 rounded-full bg-white" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
                  <span className={`relative ${model === m.key ? "text-black" : "text-white/70"}`}>{m.label}</span>
                </button>
              ))}
            </div>
            <AnimatePresence initial={false}>
              {model === "hybrid" && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                  <div className="pt-5">
                    <div className="flex justify-between text-[11px] font-semibold uppercase tracking-wider">
                      <span className="flex items-center gap-1.5 text-sky-300">
                        <Users className="h-3.5 w-3.5" /> Collaborative
                      </span>
                      <span className="font-display text-sm normal-case text-white">α = {a.toFixed(2)}</span>
                      <span className="flex items-center gap-1.5 text-brand">
                        Content <Brain className="h-3.5 w-3.5" />
                      </span>
                    </div>
                    <input type="range" min={0} max={1} step={0.05} value={a} onChange={(e) => setAlpha(parseFloat(e.target.value))} className="alpha mt-3 w-full" aria-label="Hybrid weight alpha" />
                    <p className="mt-3 flex items-start gap-2 text-[11.5px] leading-relaxed text-fog">
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      score = α × content + (1 − α) × {data?.collaborative?.toUpperCase().replace("_", "-") ?? "SVD"}. α = {data?.alpha_tuned ?? data?.alpha ?? "…"} was tuned on held-out ratings
                      {adapted
                        ? `; it is ${data!.alpha_effective!.toFixed(2)} for you because many of your ratings are newer films that collaborative filtering has no ratings for.`
                        : "."}
                    </p>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        )}

        {cold && (
          <Link href="/onboarding" className="mt-6 inline-flex items-center gap-2 rounded-full bg-white px-5 py-3 text-sm font-bold text-black active:scale-95">
            <Sparkles className="h-4 w-4" /> Tune my taste
          </Link>
        )}
      </div>

      <div className="no-scrollbar mt-8 flex gap-2 overflow-x-auto px-5 md:px-10">
        {filters.map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`shrink-0 rounded-full border px-4 py-2 text-xs font-bold transition active:scale-95 ${filter === f.key ? "border-white bg-white text-black" : "border-line-2 bg-white/[0.04] text-white/80"}`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 px-5 sm:grid-cols-2 md:px-10 lg:grid-cols-3">
        {isLoading && !data
          ? Array.from({ length: 6 }).map((_, i) => <div key={i} className="skeleton h-[148px] rounded-3xl" />)
          : data?.items.map((m, i) => <RecRow key={`${model}-${filter}-${m.id}`} m={m} i={i} />)}
      </div>
    </div>
  );
}

function RecRow({ m, i }: { m: Movie; i: number }) {
  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 10) * 0.035, duration: 0.5, ease: [0.16, 1, 0.3, 1] }}>
      <Link href={`/movie/${m.id}`} className="group flex gap-4 rounded-3xl border border-line bg-ink-2 p-3 transition hover:border-line-2 hover:bg-ink-3 active:scale-[0.99]">
        <div className="relative aspect-[2/3] w-[84px] shrink-0 overflow-hidden rounded-2xl">
          <PosterImage src={m.poster} title={m.title} year={m.year} genres={m.genres} />
          <div className="absolute left-1.5 top-1.5 rounded-md bg-black/70 px-1.5 py-0.5 font-display text-[10px] font-black backdrop-blur">{i + 1}</div>
        </div>
        <div className="flex min-w-0 flex-1 flex-col py-1">
          <div className="line-clamp-1 font-semibold">{m.title}</div>
          <div className="mt-0.5 text-xs text-fog">
            {m.year} · {m.genres.slice(0, 2).join(", ")}
          </div>
          {m.reason && <div className="mt-2 line-clamp-2 text-[12px] leading-snug text-white/80">{m.reason.type === "collaborative" ? "👥" : m.reason.type === "content" ? "🎯" : "✨"} {m.reason.text}</div>}
          {m.predicted != null && (
            <div className="mt-auto flex items-center gap-2 pt-2">
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/[0.07]">
                <motion.div
                  className="h-full rounded-full bg-gradient-to-r from-brand to-brand-2"
                  initial={{ width: 0 }}
                  animate={{ width: `${pct(m.predicted)}%` }}
                  transition={{ duration: 0.9, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
                />
              </div>
              <span className="font-display text-xs font-bold tabular-nums">{pct(m.predicted)}%<span className="ml-1 font-sans text-[10px] font-medium text-fog">match</span></span>
            </div>
          )}
          {m.content_score != null && (
            <div className="mt-1 flex gap-3 text-[10px] text-fog-2">
              <span>content {m.content_score.toFixed(1)}</span>
              <span>collab {m.collab_score?.toFixed(1)}</span>
            </div>
          )}
        </div>
      </Link>
    </motion.div>
  );
}
