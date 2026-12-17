"use client";

import { useState } from "react";

const PALETTES: [string, string, string][] = [
  ["#1b1035", "#6d28d9", "#f472b6"],
  ["#071d2b", "#0e7490", "#67e8f9"],
  ["#2a0d0d", "#b91c1c", "#fb923c"],
  ["#0d1f14", "#15803d", "#bef264"],
  ["#22140a", "#b45309", "#fde68a"],
  ["#0f1028", "#3730a3", "#a5b4fc"],
  ["#250c1d", "#be185d", "#fda4af"],
  ["#111827", "#475569", "#e2e8f0"],
  ["#1a1405", "#a16207", "#fef08a"],
  ["#06201f", "#0f766e", "#5eead4"],
];

const GENRE_GLYPH: Record<string, string> = {
  Action: "✦", Adventure: "⟡", Animation: "◐", Children: "☺", Comedy: "◠", Crime: "◆", Documentary: "◉",
  Drama: "◑", Fantasy: "✧", "Film-Noir": "◼", Horror: "✕", IMAX: "▭", Musical: "♪", Mystery: "?", Romance: "♥",
  "Sci-Fi": "◎", Thriller: "▲", War: "✚", Western: "☆",
};

function hash(s: string) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return Math.abs(h);
}

/** Generated cinematic placeholder art used until TMDB posters are available. */
export function GeneratedPoster({ title, year, genres, variant = "poster" }: { title: string; year: number | null; genres: string[]; variant?: "poster" | "backdrop" }) {
  const h = hash(title);
  const [a, b, c] = PALETTES[h % PALETTES.length];
  const angle = (h >> 4) % 360;
  const glyph = GENRE_GLYPH[genres[0]] ?? "◎";
  const long = title.length > 22;
  return (
    <div
      className="grain absolute inset-0 overflow-hidden [container-type:size]"
      style={{
        background: `radial-gradient(120% 80% at ${20 + (h % 60)}% 10%, ${c}55 0%, transparent 55%), radial-gradient(90% 70% at ${(h >> 3) % 100}% 100%, ${b}cc 0%, transparent 70%), linear-gradient(${angle}deg, ${a} 0%, ${b} 140%)`,
      }}
    >
      <div
        className="absolute -right-6 -top-4 select-none font-display font-black leading-none text-white/10"
        style={{ fontSize: variant === "poster" ? "62cqw" : "14rem" }}
        aria-hidden
      >
        {glyph}
      </div>
      {variant === "poster" && <div className="absolute inset-x-0 bottom-0 p-[9%]">
        {year && <div className="mb-[4cqw] text-[6.5cqw] font-semibold uppercase tracking-[0.3em] text-white/60">{year}</div>}
        <div
          className={`font-display font-extrabold uppercase leading-[0.95] text-white drop-shadow ${
            long ? "text-[9.5cqw]" : "text-[11.5cqw]"
          }`}
          style={{ textWrap: "balance" }}
        >
          {title}
        </div>
        <div className="mt-[5cqw] h-[2px] w-[22cqw] rounded-full" style={{ background: c }} />
      </div>}
    </div>
  );
}

export function PosterImage({
  src,
  title,
  year,
  genres,
  variant = "poster",
  priority = false,
}: {
  src: string | null;
  title: string;
  year: number | null;
  genres: string[];
  variant?: "poster" | "backdrop";
  priority?: boolean;
}) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const showImg = src && !failed;
  return (
    <>
      {(!showImg || !loaded) && <GeneratedPoster title={title} year={year} genres={genres} variant={variant} />}
      {showImg && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          draggable={false}
          src={src}
          alt={title}
          loading={priority ? "eager" : "lazy"}
          decoding="async"
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
          className={`absolute inset-0 h-full w-full object-cover transition-[opacity,filter,transform] duration-700 ${
            loaded ? "scale-100 opacity-100 blur-0" : "scale-105 opacity-0 blur-md"
          }`}
        />
      )}
    </>
  );
}
