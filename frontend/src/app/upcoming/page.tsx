"use client";

import { motion } from "framer-motion";
import useSWR from "swr";
import { CountdownCard, useNow } from "@/components/Countdown";
import type { Upcoming } from "@/lib/types";

export default function UpcomingPage() {
  const { data } = useSWR<{ items: Upcoming[] }>("/upcoming");
  const now = useNow();
  const items = [...(data?.items ?? [])].sort((a, b) => +new Date(a.release) - +new Date(b.release));
  return (
    <div className="px-5 pt-20 md:px-10 md:pt-24">
      <h1 className="font-display text-3xl font-black uppercase md:text-5xl">Upcoming</h1>
      <p className="mt-2 text-sm text-fog">Counting down to the biggest releases.</p>
      <div className="mt-8 grid gap-4 md:grid-cols-2">
        {!data && Array.from({ length: 4 }).map((_, i) => <div key={i} className="skeleton h-[200px] rounded-2xl" />)}
        {items.map((u, i) => (
          <motion.div key={u.id} initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}>
            <CountdownCard item={u} now={now} className="h-[200px] md:h-[240px]" />
          </motion.div>
        ))}
      </div>
    </div>
  );
}
