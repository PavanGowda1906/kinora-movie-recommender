"use client";

import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { Upcoming } from "@/lib/types";

function parts(ms: number) {
  const s = Math.max(0, Math.floor(ms / 1000));
  return { days: Math.floor(s / 86400), hours: Math.floor((s % 86400) / 3600), minutes: Math.floor((s % 3600) / 60), seconds: s % 60 };
}

function Digit({ value }: { value: string }) {
  return (
    <span className="relative inline-block h-[1.1em] w-[0.78em] overflow-hidden text-center align-bottom">
      <AnimatePresence initial={false} mode="popLayout">
        <motion.span
          key={value}
          initial={{ y: "-100%", opacity: 0, filter: "blur(4px)" }}
          animate={{ y: "0%", opacity: 1, filter: "blur(0px)" }}
          exit={{ y: "100%", opacity: 0, filter: "blur(4px)" }}
          transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
          className="absolute inset-0"
        >
          {value}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

function Unit({ value, label, ready }: { value: number; label: string; ready: boolean }) {
  const str = ready ? String(value).padStart(2, "0") : "--";
  return (
    <div className="flex flex-col items-center">
      <div className="flex whitespace-nowrap font-display text-[1.4rem] font-bold tabular-nums leading-none sm:text-[1.7rem] md:text-4xl">
        {str.split("").map((d, i) => (
          <Digit key={i} value={d} />
        ))}
      </div>
      <div className="mt-2 text-[9px] font-semibold uppercase tracking-[0.18em] sm:text-[10px] sm:tracking-[0.22em] text-white/70 md:text-xs">{label}</div>
    </div>
  );
}

export function useNow(interval = 1000) {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    const first = setTimeout(() => setNow(Date.now()), 0);
    const t = setInterval(() => setNow(Date.now()), interval);
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, [interval]);
  return now;
}

export function CountdownCard({ item, now, className = "" }: { item: Upcoming; now: number | null; className?: string }) {
  const target = new Date(item.release).getTime();
  const p = parts(now ? target - now : 0);
  const released = now != null && target <= now;
  const [a, b] = item.palette ?? ["#1a0b14", "#ff4f6d"];
  const card = (
    <motion.div
      whileHover={{ scale: 1.015 }}
      whileTap={{ scale: 0.98 }}
      className={`grain relative overflow-hidden rounded-2xl ring-1 ring-white/10 ${className}`}
      style={{ background: `radial-gradient(120% 120% at 50% 0%, ${b} 0%, ${a} 55%, #050505 100%)` }}
    >
      {item.backdrop && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={item.backdrop} alt="" loading="lazy" className="absolute inset-0 h-full w-full scale-105 object-cover opacity-60" />
      )}
      <div className="absolute inset-0 bg-[repeating-linear-gradient(115deg,transparent_0_22px,rgba(255,255,255,0.035)_22px_24px)]" />
      <motion.div
        className={`absolute -inset-1/2 ${item.backdrop ? "opacity-20" : "opacity-40"}`}
        style={{ background: `conic-gradient(from 0deg, transparent, ${b}88, transparent 40%)` }}
        animate={{ rotate: 360 }}
        transition={{ duration: 18, repeat: Infinity, ease: "linear" }}
      />
      <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/20 to-black/30" />
      <div className="relative flex h-full flex-col items-center justify-center px-4 py-7 text-center">
        <div className="mb-4 line-clamp-2 max-w-full font-display text-[0.95rem] font-bold uppercase tracking-[0.2em] text-white drop-shadow-lg md:text-lg">{item.headline}</div>
        {released ? (
          <div className="font-display text-2xl font-black uppercase tracking-widest text-gradient">Out now</div>
        ) : (
          <div className="flex items-start gap-2 sm:gap-3 md:gap-5">
            <Unit value={p.days} label="Days" ready={now != null} />
            <span className="font-display text-xl font-bold leading-none text-white/70 sm:text-2xl">:</span>
            <Unit value={p.hours} label="Hours" ready={now != null} />
            <span className="font-display text-xl font-bold leading-none text-white/70 sm:text-2xl">:</span>
            <Unit value={p.minutes} label="Minutes" ready={now != null} />
            <span className="font-display text-xl font-bold leading-none text-white/70 sm:text-2xl">:</span>
            <Unit value={p.seconds} label="Seconds" ready={now != null} />
          </div>
        )}
        <div className="mt-4 text-[11px] font-medium text-white/60">
          {item.headline !== item.title && <>{item.title} · </>}
          {new Date(item.release).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}
          {item.lang && LANG_NAMES[item.lang] && <> · {LANG_NAMES[item.lang]}</>}
        </div>
      </div>
    </motion.div>
  );
  return item.movieId ? (
    <Link href={`/movie/${item.movieId}`} className="block">
      {card}
    </Link>
  ) : (
    card
  );
}

const LANG_NAMES: Record<string, string> = { hi: "Hindi", kn: "Kannada", te: "Telugu", ta: "Tamil", ml: "Malayalam", en: "English" };
