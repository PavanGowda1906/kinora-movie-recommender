"use client";

import { AnimatePresence, motion, useScroll, useTransform } from "framer-motion";
import { Info, Play, Star } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { Movie } from "@/lib/types";
import { PosterImage } from "./Poster";

const DURATION = 6500;

export function Hero({ items }: { items?: Movie[] }) {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const { scrollY } = useScroll();
  const y = useTransform(scrollY, [0, 600], [0, 160]);
  const fade = useTransform(scrollY, [0, 420], [1, 0.2]);
  const n = items?.length ?? 0;

  useEffect(() => {
    if (!n || paused) return;
    const t = setTimeout(() => setI((x) => (x + 1) % n), DURATION);
    return () => clearTimeout(t);
  }, [i, n, paused]);

  if (!items) return <div className="skeleton h-[74svh] max-h-[720px] min-h-[480px] w-full" />;
  const m = items[i];

  return (
    <section
      className="relative h-[74svh] max-h-[760px] min-h-[500px] w-full overflow-hidden"
      onPointerEnter={() => setPaused(true)}
      onPointerLeave={() => setPaused(false)}
    >
      <motion.div style={{ y }} className="absolute inset-0">
        <AnimatePresence initial={false}>
          <motion.div
            key={m.id}
            initial={{ opacity: 0, scale: 1.12 }}
            animate={{ opacity: 1, scale: 1.02 }}
            exit={{ opacity: 0 }}
            transition={{ opacity: { duration: 0.9 }, scale: { duration: DURATION / 1000 + 1, ease: "linear" } }}
            className="absolute inset-0"
            drag="x"
            dragConstraints={{ left: 0, right: 0 }}
            dragElastic={0.12}
            onDragEnd={(_, info) => {
              if (info.offset.x < -60) setI((x) => (x + 1) % n);
              else if (info.offset.x > 60) setI((x) => (x - 1 + n) % n);
            }}
          >
            <PosterImage src={m.backdrop ?? m.poster} title={m.title} year={m.year} genres={m.genres} variant="backdrop" priority />
          </motion.div>
        </AnimatePresence>
      </motion.div>

      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-ink via-ink/40 to-black/40" />
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-ink/80 via-transparent to-transparent" />

      <motion.div style={{ opacity: fade }} className="pointer-events-none absolute inset-x-0 bottom-0 px-5 pb-10 md:px-10 md:pb-16">
        <AnimatePresence mode="wait">
          <motion.div
            key={m.id}
            initial="hidden"
            animate="show"
            exit="exit"
            variants={{ show: { transition: { staggerChildren: 0.07 } } }}
            className="max-w-2xl"
          >
            <motion.div variants={item} className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] backdrop-blur">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand" /> {m.source === "tmdb" ? "Now trending" : "Spotlight"} · {LANG[m.lang ?? ""] ?? m.genres[0]}
            </motion.div>
            <motion.h1 variants={item} className="font-display text-[2.4rem] font-black uppercase leading-[0.92] tracking-tight md:text-7xl" style={{ textWrap: "balance" }}>
              {m.title}
            </motion.h1>
            <motion.div variants={item} className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-white/80">
              <span className="flex items-center gap-1 font-semibold text-white">
                <Star className="h-4 w-4 fill-decent text-decent" /> {m.rating.toFixed(1)}
              </span>
              <span className="text-white/40">•</span>
              <span>{m.year}</span>
              <span className="text-white/40">•</span>
              <span>{m.genres.slice(0, 3).join(" / ")}</span>
              <span className="text-white/40">•</span>
              <span>{m.votes.toLocaleString()} {m.source === "tmdb" ? "votes" : "ratings"}</span>
            </motion.div>
            <motion.div variants={item} className="mt-6 flex gap-3">
              <Link href={`/movie/${m.id}`} className="pointer-events-auto flex items-center gap-2 rounded-full bg-white px-6 py-3 text-sm font-bold text-black transition hover:bg-white/90 active:scale-95">
                <Play className="h-4 w-4 fill-black" /> View details
              </Link>
              <Link href="/for-you" className="pointer-events-auto flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-5 py-3 text-sm font-semibold backdrop-blur transition hover:bg-white/20 active:scale-95">
                <Info className="h-4 w-4" /> Picks for me
              </Link>
            </motion.div>
          </motion.div>
        </AnimatePresence>

        <div className="mt-6 flex gap-1.5">
          {items.map((x, k) => (
            <button key={x.id} aria-label={`Show ${x.title}`} onClick={() => setI(k)} className="pointer-events-auto flex h-5 max-w-14 flex-1 items-center">
              <span className="relative block h-1 w-full overflow-hidden rounded-full bg-white/20">
              {k === i && (
                <motion.span
                  key={`${i}-${paused}`}
                  className="absolute inset-y-0 left-0 bg-white"
                  initial={{ width: "0%" }}
                  animate={{ width: paused ? "100%" : "100%" }}
                  transition={{ duration: paused ? 0 : DURATION / 1000, ease: "linear" }}
                />
              )}
              {k < i && <span className="absolute inset-0 bg-white/70" />}
              </span>
            </button>
          ))}
        </div>
      </motion.div>
    </section>
  );
}

const item = {
  hidden: { opacity: 0, y: 24, filter: "blur(6px)" },
  show: { opacity: 1, y: 0, filter: "blur(0px)", transition: { duration: 0.7, ease: [0.16, 1, 0.3, 1] as const } },
  exit: { opacity: 0, y: -10, transition: { duration: 0.25 } },
};

const LANG: Record<string, string> = { hi: "Hindi", kn: "Kannada", te: "Telugu", ta: "Tamil", ml: "Malayalam" };
