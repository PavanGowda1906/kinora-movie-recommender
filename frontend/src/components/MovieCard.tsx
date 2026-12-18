"use client";

import { motion } from "framer-motion";
import { Star } from "lucide-react";
import Link from "next/link";
import { verdictFor } from "@/lib/rating";
import type { Movie } from "@/lib/types";
import { PosterImage } from "./Poster";

type Props = {
  movie: Movie;
  size?: "sm" | "md" | "lg" | "fill";
  index?: number;
  showMeta?: boolean;
  badge?: React.ReactNode;
  rank?: number;
};

const WIDTH = { sm: "w-[118px] md:w-[150px]", md: "w-[148px] md:w-[180px]", lg: "w-[44vw] max-w-[230px] md:w-[220px]", fill: "w-full" };

export function MovieCard({ movie, size = "md", index = 0, showMeta = true, badge, rank }: Props) {
  const v = verdictFor(movie.my_rating);
  return (
    <motion.div
      initial={{ opacity: 0, y: 18 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "0px 0px -40px 0px" }}
      transition={{ duration: 0.55, delay: Math.min(index, 8) * 0.045, ease: [0.16, 1, 0.3, 1] }}
      className={`${WIDTH[size]} group`}
    >
      <Link href={`/movie/${movie.id}`} className="block outline-none">
        <motion.div
          whileTap={{ scale: 0.96 }}
          className="relative aspect-[2/3] overflow-hidden rounded-[14px] bg-ink-3 ring-1 ring-white/[0.06] transition-[box-shadow,transform] duration-500 ease-out-expo group-hover:-translate-y-1 group-hover:shadow-[0_24px_50px_-12px_rgba(0,0,0,0.85)] group-hover:ring-white/20 group-focus-visible:ring-2 group-focus-visible:ring-brand"
        >
          <div className="absolute inset-0 transition-transform duration-700 ease-out-expo group-hover:scale-[1.06]">
            <PosterImage src={movie.poster} title={movie.title} year={movie.year} genres={movie.genres} />
          </div>
          {/* hover sheen */}
          <div className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/15 to-transparent transition-transform duration-1000 ease-out-expo group-hover:translate-x-full" />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/70 to-transparent opacity-0 transition-opacity duration-500 group-hover:opacity-100" />
          {rank != null && (
            <div className="absolute left-0 top-0 rounded-br-xl bg-black/70 px-2.5 py-1 font-display text-sm font-black backdrop-blur">#{rank}</div>
          )}
          {v && (
            <div className="absolute right-2 top-2 rounded-full px-2 py-0.5 text-[10px] font-bold text-black" style={{ background: v.color }}>
              {v.emoji} {v.label}
            </div>
          )}
          {movie.kind === "tv" && (
            <div className="absolute bottom-2 left-2 rounded-md bg-black/70 px-1.5 py-0.5 text-[9px] font-black uppercase tracking-[0.12em] text-white backdrop-blur">Series</div>
          )}
          {badge}
        </motion.div>
        {showMeta && (
          <div className="mt-2.5 px-0.5">
            <div className="line-clamp-1 text-[13.5px] font-semibold leading-tight text-white/95 md:text-sm">{movie.title}</div>
            <div className="mt-1 flex items-center gap-1.5 text-[11.5px] text-fog">
              {movie.year && <span>{movie.year}</span>}
              {movie.rating > 0 && (
                <>
                  <span className="text-fog-2">•</span>
                  <Star className="h-3 w-3 fill-decent text-decent" />
                  <span>{movie.rating.toFixed(1)}</span>
                </>
              )}
              {movie.genres[0] && (
                <>
                  <span className="text-fog-2">•</span>
                  <span className="line-clamp-1">{movie.genres[0]}</span>
                </>
              )}
            </div>
            {movie.role && <div className="mt-0.5 line-clamp-1 text-[11.5px] text-brand-2/90">{movie.role}</div>}
          </div>
        )}
      </Link>
    </motion.div>
  );
}

export function CardSkeleton({ size = "md" }: { size?: Props["size"] }) {
  return (
    <div className={WIDTH[size ?? "md"]}>
      <div className="skeleton aspect-[2/3] rounded-[14px]" />
      <div className="skeleton mt-2.5 h-3.5 w-4/5 rounded" />
      <div className="skeleton mt-1.5 h-3 w-1/2 rounded" />
    </div>
  );
}
