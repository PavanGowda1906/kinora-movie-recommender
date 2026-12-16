"use client";

import { motion } from "framer-motion";
import { Bookmark } from "lucide-react";
import Link from "next/link";
import { MovieGrid } from "@/components/Section";
import { useWatchlist } from "@/lib/hooks";

export default function WatchlistPage() {
  const { data, isLoading } = useWatchlist();
  return (
    <div className="pt-20 md:pt-24">
      <div className="px-5 md:px-10">
        <h1 className="font-display text-3xl font-black uppercase md:text-5xl">Watchlist</h1>
        <p className="mt-2 text-sm text-fog">{data ? `${data.items.length} saved` : "Loading…"}</p>
      </div>
      <div className="mt-8">
        {data && data.items.length === 0 ? (
          <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} className="mx-5 grid place-items-center rounded-3xl border border-dashed border-line-2 px-6 py-16 text-center md:mx-10">
            <motion.div animate={{ y: [0, -8, 0] }} transition={{ duration: 3, repeat: Infinity }} className="grid h-16 w-16 place-items-center rounded-2xl bg-white/5">
              <Bookmark className="h-7 w-7" />
            </motion.div>
            <div className="mt-5 text-lg font-bold">Nothing saved yet</div>
            <p className="mt-1 max-w-xs text-sm text-fog">Tap the bookmark on any movie to keep it here for movie night.</p>
            <Link href="/" className="mt-6 rounded-full bg-white px-5 py-2.5 text-sm font-bold text-black active:scale-95">
              Find something
            </Link>
          </motion.div>
        ) : (
          <MovieGrid items={data?.items} loading={isLoading && !data} count={6} />
        )}
      </div>
    </div>
  );
}
