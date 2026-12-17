"use client";

import { motion } from "framer-motion";
import { ArrowLeft, Cake, MapPin } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import useSWR from "swr";
import { MovieGrid } from "@/components/Section";
import type { Person } from "@/lib/types";

function age(born: string, died: string | null) {
  const b = new Date(born);
  const e = died ? new Date(died) : new Date();
  let a = e.getFullYear() - b.getFullYear();
  if (
    e.getMonth() < b.getMonth() ||
    (e.getMonth() === b.getMonth() && e.getDate() < b.getDate())
  )
    a--;
  return a;
}

export function PersonView({ id }: { id: number }) {
  const { data: p, error } = useSWR<Person>(`/people/${id}`, {
    revalidateOnFocus: false,
  });
  const [more, setMore] = useState(false);
  const router = useRouter();

  if (error) {
    return (
      <div className="grid min-h-[80svh] place-items-center text-center">
        <div>
          <div className="text-5xl">🎭</div>
          <p className="mt-3 text-fog">We couldn&apos;t find this person.</p>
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

  const years =
    p?.movies
      .map((m) => m.year)
      .filter((y): y is number => !!y && y <= new Date().getFullYear()) ?? [];
  const bio = p?.bio ?? null;
  const long = !!bio && bio.length > 320;

  return (
    <div className="relative overflow-hidden pt-16 md:pt-20">
      {/* blurred portrait wash */}
      {p?.photo && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={p.photo}
          alt=""
          aria-hidden
          className="pointer-events-none absolute inset-x-0 top-0 h-[420px] w-full scale-125 object-cover opacity-25 blur-3xl"
        />
      )}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[460px] bg-gradient-to-b from-transparent via-ink/70 to-ink" />

      <div className="relative px-5 md:px-10">
        <button
          onClick={() =>
            window.history.length > 1 ? router.back() : router.push("/")
          }
          aria-label="Back"
          className="mt-4 grid h-10 w-10 place-items-center rounded-full bg-black/50 backdrop-blur transition active:scale-90"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>

        <div className="mt-6 flex flex-col items-center gap-6 text-center md:flex-row md:items-end md:text-left">
          <motion.div
            initial={{ opacity: 0, scale: 0.85 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
            className="h-40 w-40 shrink-0 overflow-hidden rounded-full bg-ink-3 shadow-[0_30px_60px_-15px_rgba(0,0,0,0.9)] ring-2 ring-white/15 md:h-52 md:w-52"
          >
            {p?.photo ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={p.photo}
                alt={p.name}
                className="h-full w-full object-cover"
              />
            ) : (
              <div
                className={`grid h-full w-full place-items-center text-4xl font-black text-white/50 ${p ? "" : "skeleton"}`}
              >
                {p?.name?.[0]}
              </div>
            )}
          </motion.div>
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1, duration: 0.6 }}
            className="min-w-0"
          >
            {p ? (
              <>
                {p.known_for && (
                  <div className="text-xs font-bold uppercase tracking-[0.2em] text-brand-2">
                    {p.known_for === "Acting" ? "Actor" : p.known_for}
                  </div>
                )}
                <h1
                  className="mt-1 font-display text-3xl font-black uppercase leading-none tracking-tight md:text-6xl"
                  style={{ textWrap: "balance" }}
                >
                  {p.name}
                </h1>
                <div className="mt-3 flex flex-wrap justify-center gap-x-4 gap-y-1 text-[13px] text-white/70 md:justify-start">
                  {p.born && (
                    <span className="flex items-center gap-1.5">
                      <Cake className="h-3.5 w-3.5" />
                      {new Date(p.born).toLocaleDateString(undefined, {
                        day: "numeric",
                        month: "short",
                        year: "numeric",
                      })}
                      {p.died
                        ? ` – ${new Date(p.died).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}`
                        : ` · ${age(p.born, null)}`}
                    </span>
                  )}
                  {p.place && (
                    <span className="flex items-center gap-1.5">
                      <MapPin className="h-3.5 w-3.5" /> {p.place}
                    </span>
                  )}
                </div>
              </>
            ) : (
              <div className="flex flex-col items-center gap-2 md:items-start">
                <div className="skeleton h-3 w-20 rounded" />
                <div className="skeleton h-9 w-56 rounded" />
              </div>
            )}
          </motion.div>
        </div>

        {p && (
          <div className="mt-8 grid grid-cols-3 gap-2 md:max-w-md">
            {[
              [p.total, "credits"],
              [p.movies.length, "on Kinora"],
              [
                years.length ? Math.min(...years) : "—",
                "first film",
              ],
            ].map(([v, l]) => (
              <div
                key={l}
                className="rounded-2xl border border-line bg-ink-2 px-3 py-3 text-center"
              >
                <div className="font-display text-xl font-black">{v}</div>
                <div className="text-[11px] text-fog">{l}</div>
              </div>
            ))}
          </div>
        )}

        {bio && (
          <div className="mt-8 md:max-w-3xl">
            <h3 className="text-xs font-bold uppercase tracking-[0.2em] text-fog">
              Biography
            </h3>
            <p
              className={`mt-2 whitespace-pre-line text-[15px] leading-relaxed text-white/85 ${long && !more ? "line-clamp-5" : ""}`}
            >
              {bio}
            </p>
            {long && (
              <button
                onClick={() => setMore((x) => !x)}
                className="mt-2 text-sm font-semibold text-white underline decoration-white/30 underline-offset-4"
              >
                {more ? "Show less" : "Read more"}
              </button>
            )}
          </div>
        )}
      </div>

      <section className="relative mt-10">
        <div className="mb-4 px-5 md:px-10">
          <h2 className="text-[1.6rem] font-bold">Filmography</h2>
          <p className="mt-1 text-sm text-fog">
            Films in the Kinora catalogue, newest first
          </p>
        </div>
        {p && p.movies.length === 0 ? (
          <p className="px-5 text-sm text-fog md:px-10">
            None of their films are in our catalogue yet.
          </p>
        ) : (
          <MovieGrid items={p?.movies} loading={!p} count={6} />
        )}
      </section>
    </div>
  );
}
