"use client";

import { motion } from "framer-motion";
import { Clapperboard, Flame, Gem, Languages, Megaphone, Sparkles, Timer, Trophy, Tv, Wand2 } from "lucide-react";
import Link from "next/link";
import useSWR from "swr";
import { CountdownCard, useNow } from "@/components/Countdown";
import { Hero } from "@/components/Hero";
import { MovieCard } from "@/components/MovieCard";
import { MovieRail, Rail, SectionHeader } from "@/components/Section";
import { useMe } from "@/lib/hooks";
import type { Movie, Recs, Upcoming } from "@/lib/types";

type LangRail = { code: string; name: string; items: Movie[] };
type Home = {
  spotlight: Movie[];
  trending: Movie[];
  new_releases: Movie[];
  languages: LangRail[];
  popular: Movie[];
  top_rated: Movie[];
  hidden_gems: Movie[];
  series?: Movie[];
  fetched: string | null;
};

function updatedAgo(iso: string | null | undefined) {
  if (!iso) return null;
  const t = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso).getTime();
  if (Number.isNaN(t)) return null;
  const h = Math.max(0, (Date.now() - t) / 3.6e6);
  if (h < 1) return "updated just now";
  if (h < 24) return `updated ${Math.floor(h)}h ago`;
  const d = Math.floor(h / 24);
  return `updated ${d} day${d > 1 ? "s" : ""} ago`;
}

const LANG_TAGLINE: Record<string, string> = {
  hi: "Bollywood blockbusters and gems",
  kn: "Sandalwood's biggest stories",
  te: "Tollywood mass and magic",
  ta: "Kollywood hits and cult classics",
  ml: "Mollywood's finest storytelling",
};

const GENRES = ["Action", "Sci-Fi", "Comedy", "Drama", "Thriller", "Animation", "Romance", "Horror", "Crime", "Fantasy", "Mystery", "Documentary"];

export default function ExplorePage() {
  const { data, error } = useSWR<Home>("/home");
  const { data: up } = useSWR<{ items: Upcoming[] }>("/upcoming");
  const { data: me } = useMe();
  const hasTaste = (me?.stats.ratings ?? 0) > 0;
  const { data: recs } = useSWR<Recs>(hasTaste ? "/recommendations?n=16" : null);
  const now = useNow();

  if (error) return <Offline />;

  // the user's own languages first, then the rest
  const mine = me?.user.languages ?? [];
  const langs = [...(data?.languages ?? [])].sort((a, b) => Number(mine.includes(b.code)) - Number(mine.includes(a.code)));

  return (
    <div className="space-y-12 md:space-y-16">
      <Hero items={data?.spotlight} />

      {!hasTaste && me && <OnboardingNudge />}

      {hasTaste && (
        <section>
          <SectionHeader icon={Sparkles} title="Made for you" subtitle="Hybrid AI picks from your verdicts" href="/for-you" />
          <MovieRail items={recs?.items} loading={!recs} />
        </section>
      )}

      <section>
        <SectionHeader icon={Timer} title="Most Anticipated" />
        <Rail>
          {(up?.items ?? []).map((u) => (
            <CountdownCard key={u.id} item={u} now={now} className="w-[86vw] max-w-[520px]" />
          ))}
          {!up && Array.from({ length: 2 }).map((_, i) => <div key={i} className="skeleton h-[190px] w-[86vw] max-w-[520px] rounded-2xl" />)}
        </Rail>
      </section>

      <section>
        <SectionHeader icon={Megaphone} title="Talk Of The Town" subtitle={["What everyone is watching right now", updatedAgo(data?.fetched)].filter(Boolean).join(" · ")} href="/browse/trending" />
        <div className="grid grid-cols-2 gap-4 px-5 md:hidden">
          {data
            ? data.trending.slice(0, 4).map((m, i) => <MovieCard key={m.id} movie={m} size="fill" index={i} />)
            : Array.from({ length: 4 }).map((_, i) => <div key={i} className="skeleton aspect-[2/3] rounded-[14px]" />)}
        </div>
        <div className="hidden md:block">
          <MovieRail items={data?.trending} size="lg" loading={!data} />
        </div>
      </section>

      <section>
        <SectionHeader icon={Clapperboard} title="Fresh In Cinemas" subtitle="Released in the last few months" href="/browse/new_releases" />
        <MovieRail items={data?.new_releases} loading={!data} />
      </section>

      {(data ? langs : [null, null]).map((l, i) =>
        l ? (
          <section key={l.code}>
            <SectionHeader icon={Languages} title={`${l.name} Cinema`} subtitle={LANG_TAGLINE[l.code]} href={`/browse/lang_${l.code}`} />
            <MovieRail items={l.items} />
          </section>
        ) : (
          <section key={i}>
            <div className="mx-5 mb-4 h-6 w-48 rounded skeleton md:mx-10" />
            <MovieRail loading />
          </section>
        ),
      )}

      <section>
        <SectionHeader icon={Wand2} title="Browse by mood" />
        <div className="rail">
          {GENRES.map((g, i) => (
            <motion.div key={g} initial={{ opacity: 0, scale: 0.9 }} whileInView={{ opacity: 1, scale: 1 }} viewport={{ once: true }} transition={{ delay: i * 0.03 }}>
              <Link
                href={`/genres/${encodeURIComponent(g)}`}
                className="block rounded-full border border-line-2 bg-white/[0.04] px-5 py-2.5 text-sm font-semibold text-white/90 transition hover:border-white/40 hover:bg-white/10 active:scale-95"
              >
                {g}
              </Link>
            </motion.div>
          ))}
        </div>
      </section>

      {(!data || (data.series?.length ?? 0) > 0) && (
        <section>
          <SectionHeader icon={Tv} title="Series To Binge" subtitle="The shows everyone is watching and rewatching" href="/browse/series" />
          <MovieRail items={data?.series} loading={!data} />
        </section>
      )}

      <section>
        <SectionHeader icon={Trophy} title="Top 10 All Time" subtitle="Highest rated by the MovieLens community" href="/browse/top_rated" />
        <MovieRail items={data?.top_rated.slice(0, 10)} ranked loading={!data} />
      </section>

      <section>
        <SectionHeader icon={Flame} title="Crowd Favourites" subtitle="All-time most loved" href="/browse/popular" />
        <MovieRail items={data?.popular} loading={!data} />
      </section>

      <section>
        <SectionHeader icon={Gem} title="Hidden Gems" subtitle="Loved by the few who found them" href="/browse/hidden_gems" />
        <MovieRail items={data?.hidden_gems} size="sm" loading={!data} />
      </section>
    </div>
  );
}

function OnboardingNudge() {
  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="px-5 md:px-10">
      <Link href="/onboarding" className="group relative block overflow-hidden rounded-3xl border border-line-2 p-6 md:p-8">
        <div className="absolute inset-0 bg-[radial-gradient(80%_120%_at_0%_0%,rgba(255,79,109,0.35),transparent_60%),radial-gradient(80%_120%_at_100%_100%,rgba(255,138,76,0.25),transparent_60%)]" />
        <motion.div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-brand/30 blur-3xl" animate={{ scale: [1, 1.3, 1] }} transition={{ duration: 5, repeat: Infinity }} />
        <div className="relative">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.2em] text-brand-2">
            <Sparkles className="h-4 w-4" /> 60-second setup
          </div>
          <div className="mt-2 text-2xl font-bold leading-tight md:text-3xl">Teach the AI your taste</div>
          <p className="mt-2 max-w-md text-sm text-white/70">Pick your languages and genres, then rate 5 movies. The hybrid engine does the rest.</p>
          <div className="mt-5 inline-flex items-center gap-2 rounded-full bg-white px-5 py-2.5 text-sm font-bold text-black transition group-hover:gap-3">Let&apos;s go →</div>
        </div>
      </Link>
    </motion.div>
  );
}

function Offline() {
  return (
    <div className="grid min-h-[80svh] place-items-center px-6 text-center">
      <div>
        <div className="text-5xl">📡</div>
        <h1 className="mt-4 text-2xl font-bold">Can&apos;t reach the recommendation server</h1>
        <p className="mt-2 text-sm text-fog">Start the Flask API (see README) and refresh.</p>
      </div>
    </div>
  );
}
