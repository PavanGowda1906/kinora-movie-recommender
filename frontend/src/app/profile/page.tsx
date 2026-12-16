"use client";

import { motion } from "framer-motion";
import { FlaskConical, LogOut, Sparkles } from "lucide-react";
import Link from "next/link";
import useSWR from "swr";
import { MovieGrid } from "@/components/Section";
import { useAuth } from "@/lib/auth";
import { useMe } from "@/lib/hooks";
import { VERDICTS, verdictFor } from "@/lib/rating";
import type { Movie } from "@/lib/types";

function GoogleIcon() {
  return (
    <svg viewBox="0 0 48 48" className="h-5 w-5" aria-hidden>
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.6-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.6-.4-3.5z" />
    </svg>
  );
}

export default function ProfilePage() {
  const { data: me } = useMe();
  const { data: rated } = useSWR<{ items: Movie[] }>("/me/ratings");
  const { signIn, signOutUser, firebaseUser } = useAuth();
  const user = me?.user;
  const isGoogle = user?.kind === "google";
  const counts = VERDICTS.map((v) => rated?.items.filter((m) => verdictFor(m.my_rating)?.key === v.key).length ?? 0);
  const maxW = Math.max(1, ...(me?.taste.genres.map((g) => g.weight) ?? [1]));

  return (
    <div className="pt-20 md:pt-24">
      <div className="relative mx-5 overflow-hidden rounded-3xl border border-line bg-ink-2 p-6 md:mx-10 md:p-8">
        <div className="absolute inset-0 bg-[radial-gradient(70%_100%_at_100%_0%,rgba(255,79,109,0.22),transparent_60%)]" />
        <div className="relative flex items-center gap-4">
          {user?.photo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={user.photo} alt="" referrerPolicy="no-referrer" className="h-16 w-16 rounded-2xl ring-2 ring-white/20" />
          ) : (
            <div className="grid h-16 w-16 place-items-center rounded-2xl bg-gradient-to-br from-brand to-brand-2 font-display text-2xl font-black text-black">
              {(user?.name ?? "G")[0]}
            </div>
          )}
          <div className="min-w-0">
            <div className="truncate text-xl font-bold">{user?.name ?? "Guest"}</div>
            <div className="truncate text-sm text-fog">{isGoogle ? user?.email : "Guest profile · saved on this device"}</div>
          </div>
        </div>

        <div className="relative mt-6 grid grid-cols-3 gap-3 text-center">
          {[
            { label: "Verdicts", value: me?.stats.ratings ?? "–" },
            { label: "Watchlist", value: me?.stats.watchlist ?? "–" },
            { label: "Avg rating", value: me?.taste.average?.toFixed(1) ?? "–" },
          ].map((s) => (
            <div key={s.label} className="rounded-2xl bg-white/[0.04] py-3">
              <div className="font-display text-2xl font-black">{s.value}</div>
              <div className="mt-0.5 text-[11px] uppercase tracking-wider text-fog">{s.label}</div>
            </div>
          ))}
        </div>

        <div className="relative mt-6">
          {isGoogle || firebaseUser ? (
            <button onClick={signOutUser} className="flex h-12 w-full items-center justify-center gap-2 rounded-full border border-line-2 text-sm font-semibold transition hover:bg-white/10">
              <LogOut className="h-4 w-4" /> Sign out
            </button>
          ) : (
            <button onClick={signIn} className="flex h-12 w-full items-center justify-center gap-3 rounded-full bg-white text-sm font-bold text-black transition active:scale-[0.98]">
              <GoogleIcon /> Continue with Google
            </button>
          )}
        </div>
      </div>

      <div className="mx-5 mt-4 grid gap-4 md:mx-10 md:grid-cols-2">
        <div className="rounded-3xl border border-line bg-ink-2 p-5">
          <h3 className="text-xs font-bold uppercase tracking-[0.2em] text-fog">Your taste DNA</h3>
          {me?.taste.genres.length ? (
            <div className="mt-4 space-y-2.5">
              {me.taste.genres.map((g, i) => (
                <div key={g.genre} className="flex items-center gap-3 text-sm">
                  <span className="w-24 shrink-0 text-white/85">{g.genre}</span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-white/[0.06]">
                    <motion.div className="h-full rounded-full bg-gradient-to-r from-brand to-brand-2" initial={{ width: 0 }} animate={{ width: `${(g.weight / maxW) * 100}%` }} transition={{ delay: i * 0.06, duration: 0.9, ease: [0.16, 1, 0.3, 1] }} />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-sm text-fog">Rate a few movies and your genre fingerprint appears here.</p>
          )}
        </div>
        <div className="rounded-3xl border border-line bg-ink-2 p-5">
          <h3 className="text-xs font-bold uppercase tracking-[0.2em] text-fog">Verdict split</h3>
          <div className="mt-4 grid grid-cols-4 gap-2">
            {VERDICTS.map((v, i) => (
              <div key={v.key} className="rounded-2xl bg-white/[0.04] py-3 text-center">
                <div className="text-xl">{v.emoji}</div>
                <div className="mt-1 font-display text-lg font-black" style={{ color: v.color }}>
                  {counts[i]}
                </div>
                <div className="text-[10px] text-fog">{v.label}</div>
              </div>
            ))}
          </div>
          <div className="mt-4 flex gap-2">
            <Link href="/onboarding" className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-line-2 py-2.5 text-xs font-semibold hover:bg-white/10">
              <Sparkles className="h-3.5 w-3.5" /> Tune taste
            </Link>
            <Link href="/lab" className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-line-2 py-2.5 text-xs font-semibold hover:bg-white/10">
              <FlaskConical className="h-3.5 w-3.5" /> Model Lab
            </Link>
          </div>
        </div>
      </div>

      <div className="mt-10">
        <h2 className="mb-4 px-5 text-[1.6rem] font-bold md:px-10">Your verdicts</h2>
        {rated && rated.items.length === 0 ? (
          <p className="px-5 text-sm text-fog md:px-10">No verdicts yet.</p>
        ) : (
          <MovieGrid items={rated?.items} loading={!rated} count={6} />
        )}
      </div>
    </div>
  );
}
