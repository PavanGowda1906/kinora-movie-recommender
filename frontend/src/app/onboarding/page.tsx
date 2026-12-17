"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Check, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import useSWR, { mutate } from "swr";
import { PosterImage } from "@/components/Poster";
import { api } from "@/lib/api";
import { useMe } from "@/lib/hooks";
import { VERDICTS } from "@/lib/rating";
import { toast } from "@/lib/toast";
import type { Language, Movie } from "@/lib/types";

const GOAL = 5;

export default function Onboarding() {
  const { data } = useSWR<{ items: Movie[]; genres: string[]; languages: Language[] }>("/onboarding");
  const { data: me } = useMe();
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [picked, setGenres] = useState<string[] | null>(null);
  const genres = picked ?? me?.user.genres ?? [];
  const [pickedLangs, setLangs] = useState<string[] | null>(null);
  const langs = pickedLangs ?? me?.user.languages ?? [];
  const [ratings, setRatings] = useState<Record<number, number>>({});
  const [open, setOpen] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);

  const count = Object.keys(ratings).length;
  // films in your languages first, then by genre overlap
  const affinity = (m: Movie) => (m.lang && langs.includes(m.lang) ? 3 : 0) + m.genres.filter((g) => genres.includes(g)).length;

  const finish = async () => {
    setSaving(true);
    try {
      await api("/me", { method: "PATCH", json: { genres, languages: langs, onboarded: true } });
      await Promise.all(Object.entries(ratings).map(([id, r]) => api(`/ratings/${id}`, { method: "PUT", json: { rating: r } })));
      await mutate(() => true);
      toast("Taste profile ready ✨");
      router.push("/for-you");
    } catch {
      toast("Something went wrong saving your picks.");
      setSaving(false);
    }
  };

  return (
    <div className="px-5 pt-20 md:px-10 md:pt-24">
      <div className="mx-auto max-w-4xl">
        <div className="flex gap-1.5">
          {[0, 1].map((s) => (
            <div key={s} className="h-1 flex-1 overflow-hidden rounded-full bg-white/10">
              <motion.div className="h-full bg-gradient-to-r from-brand to-brand-2" animate={{ width: step > s ? "100%" : step === s ? (s === 1 ? `${Math.min(100, (count / GOAL) * 100)}%` : genres.length ? "60%" : "10%") : "0%" }} />
            </div>
          ))}
        </div>

        <AnimatePresence mode="wait">
          {step === 0 ? (
            <motion.div key="g" initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -30 }} transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}>
              <h1 className="mt-8 font-display text-3xl font-black uppercase leading-none md:text-5xl">What do you love?</h1>
              <p className="mt-3 text-sm text-fog">Pick your languages and a few genres. This helps the cold-start model before you&apos;ve rated anything.</p>
              <h2 className="mt-8 text-xs font-bold uppercase tracking-[0.2em] text-fog">Languages you watch</h2>
              <div className="mt-3 flex flex-wrap gap-2.5">
                {(data?.languages ?? []).map((l, i) => {
                  const on = langs.includes(l.code);
                  return (
                    <motion.button
                      key={l.code}
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: i * 0.03 }}
                      whileTap={{ scale: 0.9 }}
                      onClick={() => setLangs(on ? langs.filter((y) => y !== l.code) : [...langs, l.code])}
                      className={`flex items-center gap-1.5 rounded-full border px-4 py-2.5 text-sm font-semibold transition ${on ? "border-transparent bg-gradient-to-r from-brand to-brand-2 text-white" : "border-line-2 bg-white/[0.04] text-white/85"}`}
                    >
                      {on && <Check className="h-4 w-4" />} {l.name}
                    </motion.button>
                  );
                })}
              </div>
              <h2 className="mt-8 text-xs font-bold uppercase tracking-[0.2em] text-fog">Genres</h2>
              <div className="mt-3 flex flex-wrap gap-2.5">
                {(data?.genres ?? []).filter((g) => g !== "IMAX").map((g, i) => {
                  const on = genres.includes(g);
                  return (
                    <motion.button
                      key={g}
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: i * 0.025 }}
                      whileTap={{ scale: 0.9 }}
                      onClick={() => setGenres(on ? genres.filter((y) => y !== g) : [...genres, g])}
                      className={`flex items-center gap-1.5 rounded-full border px-4 py-2.5 text-sm font-semibold transition ${on ? "border-white bg-white text-black" : "border-line-2 bg-white/[0.04] text-white/85"}`}
                    >
                      {on && <Check className="h-4 w-4" />} {g}
                    </motion.button>
                  );
                })}
              </div>
              <button onClick={() => setStep(1)} disabled={!genres.length && !langs.length} className="mt-10 h-12 w-full rounded-full bg-white text-sm font-bold text-black transition disabled:opacity-30 md:w-64">
                Continue
              </button>
            </motion.div>
          ) : (
            <motion.div key="r" initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -30 }} transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}>
              <h1 className="mt-8 font-display text-3xl font-black uppercase leading-none md:text-5xl">Rate what you&apos;ve seen</h1>
              <p className="mt-3 text-sm text-fog">
                Tap a poster and give a verdict. <span className="font-semibold text-white">{count}</span> / {GOAL} to unlock AI picks.
              </p>
              <div className="mt-6 grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-6">
                {[...(data?.items ?? [])]
                  .sort((x, y) => affinity(y) - affinity(x))
                  .map((m, i) => {
                  const r = ratings[m.id];
                  const v = VERDICTS.find((x) => x.value === r);
                  return (
                    <motion.div key={m.id} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 18) * 0.025 }} className="relative">
                      <button onClick={() => setOpen(open === m.id ? null : m.id)} className="relative block aspect-[2/3] w-full overflow-hidden rounded-xl ring-1 ring-white/10" aria-label={m.title}>
                        <PosterImage src={m.poster} title={m.title} year={m.year} genres={m.genres} />
                        {v && (
                          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="absolute inset-0 grid place-items-center bg-black/55">
                            <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 500, damping: 15 }} className="text-4xl">
                              {v.emoji}
                            </motion.span>
                          </motion.div>
                        )}
                      </button>
                      <AnimatePresence>
                        {open === m.id && (
                          <motion.div
                            initial={{ opacity: 0, y: 6, scale: 0.9 }}
                            animate={{ opacity: 1, y: 0, scale: 1 }}
                            exit={{ opacity: 0, scale: 0.9 }}
                            className="absolute inset-x-1 bottom-1 z-10 grid grid-cols-2 gap-1 rounded-xl bg-ink/95 p-1 backdrop-blur"
                          >
                            {VERDICTS.map((x) => (
                              <button
                                key={x.key}
                                onClick={() => {
                                  setRatings((rs) => ({ ...rs, [m.id]: x.value }));
                                  setOpen(null);
                                }}
                                className="rounded-lg py-1.5 text-[11px] font-bold transition hover:bg-white/10"
                                style={{ color: x.color }}
                              >
                                {x.emoji} {x.label}
                              </button>
                            ))}
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </motion.div>
                  );
                })}
              </div>
              <div className="sticky bottom-[calc(5rem+var(--safe-bottom))] mt-8 flex gap-3 py-3 md:bottom-4">
                <button onClick={() => setStep(0)} className="h-12 rounded-full border border-line-2 bg-ink px-6 text-sm font-semibold">
                  Back
                </button>
                <button onClick={finish} disabled={count < Math.min(GOAL, 1) || saving} className="flex h-12 flex-1 items-center justify-center gap-2 rounded-full bg-white text-sm font-bold text-black shadow-2xl transition disabled:opacity-30">
                  <Sparkles className="h-4 w-4" /> {saving ? "Building your profile…" : count >= GOAL ? "Show my picks" : `Rate ${GOAL - count} more (or finish)`}
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
