"use client";

import { motion } from "framer-motion";
import { ChevronLeft, ChevronRight, ChevronRight as Arrow, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useRef } from "react";
import type { Movie } from "@/lib/types";
import { CardSkeleton, MovieCard } from "./MovieCard";

export function SectionHeader({ icon: Icon, title, subtitle, href, action }: { icon?: LucideIcon; title: string; subtitle?: string; href?: string; action?: React.ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -12 }}
      whileInView={{ opacity: 1, x: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
      className="mb-4 flex items-end justify-between gap-4 px-5 md:px-10"
    >
      <div className="min-w-0">
        <h2 className="flex items-center gap-3 text-[1.6rem] font-bold leading-tight tracking-tight md:text-[1.85rem]">
          {Icon && <Icon className="h-7 w-7 shrink-0 text-white/90" strokeWidth={2} />}
          <span className="truncate">{title}</span>
        </h2>
        {subtitle && <p className="mt-1 text-sm text-fog">{subtitle}</p>}
      </div>
      {action}
      {href && (
        <Link href={href} className="flex shrink-0 items-center gap-0.5 rounded-full border border-line-2 px-3 py-1.5 text-xs font-semibold text-white/80 transition hover:bg-white/10">
          See all <Arrow className="h-3.5 w-3.5" />
        </Link>
      )}
    </motion.div>
  );
}

export function Rail({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const scroll = (dir: number) => ref.current?.scrollBy({ left: dir * ref.current.clientWidth * 0.8, behavior: "smooth" });
  return (
    <div className="group/rail relative">
      <div ref={ref} className="rail pb-2">
        {children}
      </div>
      {[-1, 1].map((d) => (
        <button
          key={d}
          aria-label={d < 0 ? "Scroll left" : "Scroll right"}
          onClick={() => scroll(d)}
          className={`absolute top-[38%] hidden h-11 w-11 -translate-y-1/2 place-items-center rounded-full border border-line-2 bg-ink/80 opacity-0 backdrop-blur transition hover:bg-ink-4 group-hover/rail:opacity-100 md:grid ${
            d < 0 ? "left-3" : "right-3"
          }`}
        >
          {d < 0 ? <ChevronLeft className="h-5 w-5" /> : <ChevronRight className="h-5 w-5" />}
        </button>
      ))}
    </div>
  );
}

export function MovieRail({ items, size = "md", ranked = false, loading }: { items?: Movie[]; size?: "sm" | "md" | "lg"; ranked?: boolean; loading?: boolean }) {
  if (loading || !items) {
    return (
      <Rail>
        {Array.from({ length: 8 }).map((_, i) => (
          <CardSkeleton key={i} size={size} />
        ))}
      </Rail>
    );
  }
  return (
    <Rail>
      {items.map((m, i) => (
        <MovieCard key={m.id} movie={m} size={size} index={i} rank={ranked ? i + 1 : undefined} />
      ))}
    </Rail>
  );
}

export function MovieGrid({ items, loading, count = 12 }: { items?: Movie[]; loading?: boolean; count?: number }) {
  return (
    <div className="grid grid-cols-2 gap-x-4 gap-y-6 px-5 sm:grid-cols-3 md:grid-cols-4 md:px-10 lg:grid-cols-5 xl:grid-cols-6">
      {loading || !items
        ? Array.from({ length: count }).map((_, i) => <CardSkeleton key={i} size="fill" />)
        : items.map((m, i) => <MovieCard key={m.id} movie={m} size="fill" index={i % 12} />)}
    </div>
  );
}
