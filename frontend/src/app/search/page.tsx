"use client";

import { motion } from "framer-motion";
import { Search, X } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { MovieGrid, Rail } from "@/components/Section";
import type { Movie } from "@/lib/types";

type PersonHit = { id: number; name: string; photo: string | null; known_for: string | null; titles: string[] };

const SUGGESTIONS = ["K.G.F", "RRR", "Interstellar", "Kantara", "3 Idiots", "Spirited Away", "Premam", "Vikram", "Inception", "Yash", "Christopher Nolan", "Dangal"];

function SearchInner() {
  const params = useSearchParams();
  const router = useRouter();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [dq, setDq] = useState(q);
  const ref = useRef<HTMLInputElement>(null);

  useEffect(() => ref.current?.focus(), []);
  useEffect(() => {
    const t = setTimeout(() => {
      setDq(q.trim());
      router.replace(q.trim() ? `/search?q=${encodeURIComponent(q.trim())}` : "/search", { scroll: false });
    }, 200);
    return () => clearTimeout(t);
  }, [q, router]);

  const { data, isLoading } = useSWR<{ items: Movie[] }>(dq ? `/search?q=${encodeURIComponent(dq)}&n=36` : null);
  const { data: people } = useSWR<{ items: PersonHit[] }>(dq.length >= 3 ? `/people/search?q=${encodeURIComponent(dq)}` : null, {
    revalidateOnFocus: false,
  });
  const hasPeople = !!people && people.items.length > 0;

  return (
    <div className="pt-20 md:pt-24">
      <div className="sticky top-16 z-30 bg-ink/90 px-5 py-3 backdrop-blur-xl md:top-[72px] md:px-10">
        <motion.div initial={{ scale: 0.97, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="flex h-14 items-center gap-3 rounded-2xl border border-line-2 bg-ink-3 px-4 focus-within:border-white/40">
          <Search className="h-5 w-5 text-fog" />
          <input
            ref={ref}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search movies, actors, directors"
            className="h-full flex-1 bg-transparent text-base outline-none placeholder:text-fog-2"
            enterKeyHint="search"
          />
          {q && (
            <button onClick={() => setQ("")} aria-label="Clear" className="grid h-8 w-8 place-items-center rounded-full bg-white/10">
              <X className="h-4 w-4" />
            </button>
          )}
        </motion.div>
      </div>

      {!dq ? (
        <div className="px-5 pt-6 md:px-10">
          <div className="text-xs font-bold uppercase tracking-[0.2em] text-fog">Try</div>
          <div className="mt-3 flex flex-wrap gap-2">
            {SUGGESTIONS.map((s, i) => (
              <motion.button
                key={s}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.03 }}
                onClick={() => setQ(s)}
                className="rounded-full border border-line-2 bg-white/[0.04] px-4 py-2 text-sm transition hover:bg-white/10"
              >
                {s}
              </motion.button>
            ))}
          </div>
        </div>
      ) : (
        <>
          {hasPeople && (
            <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="pt-4">
              <div className="mb-3 px-5 text-xs font-bold uppercase tracking-[0.2em] text-fog md:px-10">People</div>
              <Rail>
                {people!.items.map((p) => (
                  <Link key={p.id} href={`/person/${p.id}`} className="group block w-[84px] text-center md:w-[100px]">
                    <div className="aspect-square overflow-hidden rounded-full bg-ink-3 ring-1 ring-white/10 transition group-hover:ring-white/40 group-active:scale-95">
                      {p.photo && (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={p.photo} alt={p.name} loading="lazy" draggable={false} className="h-full w-full object-cover" />
                      )}
                    </div>
                    <div className="mt-2 line-clamp-2 text-xs font-semibold leading-tight">{p.name}</div>
                    <div className="mt-0.5 line-clamp-1 text-[11px] text-fog">{p.known_for === "Acting" ? "Actor" : p.known_for}</div>
                  </Link>
                ))}
              </Rail>
              {(data?.items.length ?? 0) > 0 && <div className="mb-1 mt-5 px-5 text-xs font-bold uppercase tracking-[0.2em] text-fog md:px-10">Movies</div>}
            </motion.section>
          )}
          {data && data.items.length === 0 ? (
            !hasPeople && <p className="px-5 pt-10 text-center text-fog md:px-10">No movies match “{dq}”.</p>
          ) : (
            <div className="pt-4">
              <MovieGrid items={data?.items} loading={isLoading && !data} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense>
      <SearchInner />
    </Suspense>
  );
}
