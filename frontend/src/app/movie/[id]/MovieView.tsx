"use client";

import { motion, useScroll, useTransform } from "framer-motion";
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Clock,
  ExternalLink,
  Share2,
  Star,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import useSWR from "swr";
import {
  BookTickets,
  CastRail,
  CrewLine,
  TrailerButton,
  TrailerModal,
  TrailerSection,
  WhereToWatch,
} from "@/components/FilmExtras";
import { PosterImage } from "@/components/Poster";
import { RateSheet } from "@/components/RateSheet";
import { MovieRail, SectionHeader } from "@/components/Section";
import { useActions } from "@/lib/hooks";
import { VERDICTS, verdictFor } from "@/lib/rating";
import { toast } from "@/lib/toast";
import type { MovieDetail, MovieExtras } from "@/lib/types";

export function MovieView({ id }: { id: number }) {
  const { data: m, error } = useSWR<MovieDetail>(`/movies/${id}`);
  const { data: extras } = useSWR<MovieExtras>(`/movies/${id}/extras`, {
    revalidateOnFocus: false,
  });
  const [rateOpen, setRateOpen] = useState(false);
  const [trailerOpen, setTrailerOpen] = useState(false);
  const openTrailer = useCallback(() => setTrailerOpen(true), []);
  const closeTrailer = useCallback(() => setTrailerOpen(false), []);
  const { toggleWatch } = useActions();
  const router = useRouter();
  const { scrollY } = useScroll();
  const bgY = useTransform(scrollY, [0, 500], [0, 140]);
  const bgScale = useTransform(scrollY, [0, 500], [1.05, 1.18]);
  const bgOpacity = useTransform(scrollY, [0, 500], [1, 0.35]);

  if (error) {
    return (
      <div className="grid min-h-[80svh] place-items-center text-center">
        <div>
          <div className="text-5xl">🎞️</div>
          <p className="mt-3 text-fog">
            This movie isn&apos;t in our catalogue.
          </p>
          <Link
            href="/"
            className="mt-5 inline-block rounded-full bg-white px-5 py-2.5 text-sm font-bold text-black"
          >
            Back to Explore
          </Link>
        </div>
      </div>
    );
  }
  if (!m) return <DetailSkeleton />;

  const mine = verdictFor(m.my_rating?.rating);
  const total = m.distribution.reduce((a, b) => a + b, 0) || 1;
  const hasBreakdown = m.distribution.some((x) => x > 0);
  const upcoming = !!m.release_date && new Date(m.release_date) > new Date();
  const kind = m.genres.slice(0, 2).join(" and ").toLowerCase() || "feature";
  const overview =
    m.overview ??
    `${/^[aeiou]/.test(kind) ? "An" : "A"} ${kind} ${m.kind === "tv" ? "series" : "film"}${m.year ? ` from ${m.year}` : ""}${
      m.tags.length
        ? `, remembered for being ${m.tags.slice(0, 3).join(", ")}`
        : ""
    }. Rated ${m.rating.toFixed(1)}/5 across ${m.votes} community ratings.`;

  const share = async () => {
    const url = window.location.href;
    try {
      if (navigator.share) await navigator.share({ title: m.title, url });
      else {
        await navigator.clipboard.writeText(url);
        toast("Link copied");
      }
    } catch {}
  };

  return (
    <div>
      {/* backdrop */}
      <div className="relative h-[62svh] max-h-[640px] min-h-[420px] overflow-hidden">
        <motion.div
          style={{ y: bgY, scale: bgScale, opacity: bgOpacity }}
          className="absolute inset-0"
        >
          <PosterImage
            src={m.backdrop ?? m.poster}
            title={m.title}
            year={m.year}
            genres={m.genres}
            variant="backdrop"
            priority
          />
        </motion.div>
        <div className="absolute inset-0 bg-gradient-to-t from-ink via-ink/50 to-black/30" />
        <button
          onClick={() =>
            window.history.length > 1 ? router.back() : router.push("/")
          }
          aria-label="Back"
          className="absolute left-4 top-20 grid h-10 w-10 place-items-center rounded-full bg-black/50 backdrop-blur transition active:scale-90 md:left-10"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
      </div>

      <div className="relative -mt-44 px-5 md:-mt-56 md:px-10">
        <div className="flex gap-5 md:gap-8">
          <motion.div
            initial={{ opacity: 0, y: 30, rotate: -2 }}
            animate={{ opacity: 1, y: 0, rotate: 0 }}
            transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
            className="relative aspect-[2/3] w-[120px] shrink-0 overflow-hidden rounded-2xl shadow-[0_30px_60px_-15px_rgba(0,0,0,0.9)] ring-1 ring-white/15 md:w-[230px]"
          >
            <PosterImage
              src={m.poster}
              title={m.title}
              year={m.year}
              genres={m.genres}
              priority
            />
          </motion.div>
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1, duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
            className="flex min-w-0 flex-1 flex-col justify-end pb-1 [container-type:inline-size]"
          >
            <h1
              className="font-display text-[min(1.55rem,calc(100cqw/(var(--longest)*0.9)))] font-black uppercase leading-[0.98] tracking-tight md:text-6xl"
              style={{
                textWrap: "balance",
                ["--longest" as string]: Math.max(
                  8,
                  ...m.title.split(/\s+/).map((w) => w.length),
                ),
              }}
            >
              {m.title}
            </h1>
            {m.tagline && (
              <p className="mt-2 hidden text-white/70 italic md:block">
                {m.tagline}
              </p>
            )}
            <div className="mt-3 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[13px] text-white/75">
              {m.year && <span>{m.year}</span>}
              {m.kind === "tv" && m.seasons && (
                <span>
                  {m.seasons} season{m.seasons > 1 ? "s" : ""}
                  {m.episodes ? ` · ${m.episodes} episodes` : ""}
                </span>
              )}
              {m.runtime && (
                <span className="flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" />{" "}
                  {m.kind === "tv" ? `${m.runtime}m / episode` : `${Math.floor(m.runtime / 60)}h ${m.runtime % 60}m`}
                </span>
              )}
              {m.kind === "tv" && m.status && (
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${m.status === "Returning Series" ? "bg-emerald-500/20 text-emerald-300" : "bg-white/10 text-white/70"}`}>
                  {m.status === "Returning Series" ? "Ongoing" : m.status}
                </span>
              )}
              {m.votes > 0 && (
                <span className="flex items-center gap-1">
                  <Users className="h-3.5 w-3.5" /> {m.votes}
                </span>
              )}
              {m.language && m.language !== "English" && (
                <span className="rounded-full bg-brand/20 px-2 py-0.5 text-[11px] font-semibold text-brand-2">
                  {m.language}
                </span>
              )}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {m.genres.map((g) => (
                <Link
                  key={g}
                  href={`/genres/${encodeURIComponent(g)}`}
                  className="rounded-full border border-line-2 bg-white/5 px-2.5 py-1 text-[11px] font-medium text-white/85 transition hover:bg-white/15"
                >
                  {g}
                </Link>
              ))}
            </div>
          </motion.div>
        </div>

        {/* actions */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="mt-6 flex gap-2.5 md:max-w-xl"
        >
          <button
            onClick={() => setRateOpen(true)}
            className="flex h-12 flex-1 items-center justify-center gap-2 rounded-full text-sm font-bold text-black transition active:scale-[0.97]"
            style={{ background: mine ? mine.color : "white" }}
          >
            {mine ? (
              <>
                {mine.emoji} You said: {mine.label}
              </>
            ) : (
              <>
                <Star className="h-4 w-4" /> Rate this {m.kind === "tv" ? "series" : "movie"}
              </>
            )}
          </button>
          <motion.button
            whileTap={{ scale: 0.85 }}
            onClick={() => toggleWatch(m, !m.in_watchlist)}
            aria-label={
              m.in_watchlist ? "Remove from watchlist" : "Add to watchlist"
            }
            className={`grid h-12 w-12 place-items-center rounded-full border transition ${m.in_watchlist ? "border-brand bg-brand/15 text-brand" : "border-line-2 bg-white/5"}`}
          >
            {m.in_watchlist ? (
              <BookmarkCheck className="h-5 w-5" />
            ) : (
              <Bookmark className="h-5 w-5" />
            )}
          </motion.button>
          <TrailerButton extras={extras} onPlay={openTrailer} />
          <button
            onClick={share}
            aria-label="Share"
            className="grid h-12 w-12 place-items-center rounded-full border border-line-2 bg-white/5 transition active:scale-90"
          >
            <Share2 className="h-5 w-5" />
          </button>
        </motion.div>
        {m.in_theatres && <BookTickets />}

        <div className="mt-8 grid gap-8 md:grid-cols-[1.3fr_1fr] md:gap-12">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-[0.2em] text-fog">
              Storyline
            </h3>
            <p className="mt-2 text-[15px] leading-relaxed text-white/85">
              {overview}
            </p>
            <CrewLine extras={extras} />
            {m.tags.length > 0 && (
              <div className="mt-5 flex flex-wrap gap-1.5">
                {m.tags.map((t) => (
                  <span
                    key={t}
                    className="rounded-md bg-white/[0.06] px-2 py-1 text-[11px] text-white/70"
                  >
                    #{t}
                  </span>
                ))}
              </div>
            )}
            <div className="mt-5 flex gap-4 text-xs text-fog">
              {m.imdbId && (
                <a
                  href={`https://www.imdb.com/title/${m.imdbId}/`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 hover:text-white"
                >
                  IMDb <ExternalLink className="h-3 w-3" />
                </a>
              )}
              {(m.tmdb_url ?? m.tmdbId) && (
                <a
                  href={m.tmdb_url ?? `https://www.themoviedb.org/movie/${m.tmdbId}`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 hover:text-white"
                >
                  TMDB <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          </div>

          {/* community meter */}
          <div>
            <div className="rounded-3xl border border-line bg-ink-2 p-5">
              <div className="flex items-end justify-between">
                <div>
                  <h3 className="text-xs font-bold uppercase tracking-[0.2em] text-fog">
                    {m.source === "tmdb" ? "TMDB verdict" : "Community verdict"}
                  </h3>
                  {upcoming ? (
                    <div className="mt-1 font-display text-2xl font-black">
                      Coming{" "}
                      {new Date(m.release_date!).toLocaleDateString(undefined, {
                        day: "numeric",
                        month: "short",
                        year: "numeric",
                      })}
                    </div>
                  ) : (
                    <div className="mt-1 flex items-baseline gap-1.5">
                      <span className="font-display text-4xl font-black">
                        {m.rating.toFixed(1)}
                      </span>
                      <span className="text-sm text-fog">/ 5</span>
                    </div>
                  )}
                </div>
                {!upcoming && verdictFor(m.rating) && (
                  <span
                    className="rounded-full px-3 py-1 text-xs font-bold text-black"
                    style={{ background: verdictFor(m.rating)!.color }}
                  >
                    {verdictFor(m.rating)!.emoji} {verdictFor(m.rating)!.label}
                  </span>
                )}
              </div>
              {!hasBreakdown && (
                <p className="mt-4 text-xs leading-relaxed text-fog">
                  {upcoming
                    ? "Not released yet. Add it to your watchlist and rate it once you've seen it."
                    : `${m.votes.toLocaleString()} votes on TMDB. ${m.kind === "tv" ? "Series aren't" : "This film isn't"} in the MovieLens data, so the AI places ${m.kind === "tv" ? "them" : "it"} by what ${m.kind === "tv" ? "they're" : "it's"} about (content-based) until Kinora users rate ${m.kind === "tv" ? "them" : "it"}.`}
                </p>
              )}
              {hasBreakdown && (
                <div className="mt-5 space-y-3">
                  {VERDICTS.map((v, k) => {
                    const p = Math.round((m.distribution[k] / total) * 100);
                    return (
                      <div
                        key={v.key}
                        className="flex items-center gap-3 text-xs"
                      >
                        <span className="w-24 shrink-0 font-semibold">
                          {v.emoji} {v.label}
                        </span>
                        <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-white/[0.06]">
                          <motion.div
                            className="h-full rounded-full"
                            style={{ background: v.color }}
                            initial={{ width: 0 }}
                            whileInView={{ width: `${p}%` }}
                            viewport={{ once: true }}
                            transition={{
                              duration: 1,
                              delay: 0.1 * k,
                              ease: [0.16, 1, 0.3, 1],
                            }}
                          />
                        </div>
                        <span className="w-9 text-right tabular-nums text-fog">
                          {p}%
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
            <WhereToWatch extras={extras} upcoming={upcoming} />
          </div>
        </div>
      </div>

      <div className="mt-12 space-y-12">
        <CastRail extras={extras} />
        <TrailerSection extras={extras} onPlay={openTrailer} />
        {m.similar.length > 0 && (
          <section>
            <SectionHeader
              title="More like this"
              subtitle="Content-based · TF-IDF on genres & tags"
            />
            <MovieRail items={m.similar} size="sm" />
          </section>
        )}
        {m.also_liked.length > 0 && (
          <section>
            <SectionHeader
              title="Fans also loved"
              subtitle="Collaborative filtering · item-to-item"
            />
            <MovieRail items={m.also_liked} size="sm" />
          </section>
        )}
        <section className="px-5 md:px-10">
          <h2 className="text-[1.6rem] font-bold">Takes</h2>
          {m.reviews.length === 0 ? (
            <button
              onClick={() => setRateOpen(true)}
              className="mt-4 w-full rounded-2xl border border-dashed border-line-2 p-6 text-sm text-fog transition hover:border-white/30 hover:text-white"
            >
              No takes yet. Be the first to drop one ✍️
            </button>
          ) : (
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {m.reviews.map((r, k) => {
                const v = verdictFor(r.rating)!;
                return (
                  <motion.div
                    key={k}
                    initial={{ opacity: 0, y: 12 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    className="rounded-2xl border border-line bg-ink-2 p-4"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5">
                        {r.photo ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={r.photo}
                            alt=""
                            className="h-8 w-8 rounded-full"
                            referrerPolicy="no-referrer"
                          />
                        ) : (
                          <div className="grid h-8 w-8 place-items-center rounded-full bg-ink-4 text-xs font-bold">
                            {(r.name ?? "G")[0]}
                          </div>
                        )}
                        <span className="text-sm font-semibold">
                          {r.name ?? "Guest"}
                        </span>
                      </div>
                      <span
                        className="rounded-full px-2 py-0.5 text-[10px] font-bold text-black"
                        style={{ background: v.color }}
                      >
                        {v.emoji} {v.label}
                      </span>
                    </div>
                    <p className="mt-3 text-sm leading-relaxed text-white/85">
                      {r.review}
                    </p>
                  </motion.div>
                );
              })}
            </div>
          )}
        </section>
      </div>

      <TrailerModal extras={extras} open={trailerOpen} onClose={closeTrailer} />
      <RateSheet
        open={rateOpen}
        onClose={() => setRateOpen(false)}
        movie={m}
        current={m.my_rating}
      />
    </div>
  );
}

function DetailSkeleton() {
  return (
    <div>
      <div className="skeleton h-[62svh] max-h-[640px] min-h-[420px]" />
      <div className="relative -mt-44 flex gap-5 px-5 md:px-10">
        <div className="skeleton aspect-[2/3] w-[120px] rounded-2xl md:w-[230px]" />
        <div className="flex flex-1 flex-col justify-end gap-3 pb-2">
          <div className="skeleton h-8 w-3/4 rounded" />
          <div className="skeleton h-4 w-1/2 rounded" />
        </div>
      </div>
    </div>
  );
}
