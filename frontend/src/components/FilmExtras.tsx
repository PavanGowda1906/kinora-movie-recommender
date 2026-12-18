"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ExternalLink, Play, Ticket, X } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { createPortal } from "react-dom";
import type { MovieExtras, Provider } from "@/lib/types";
import { Rail, SectionHeader } from "./Section";

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0])
    .join("");
}

export function CrewLine({ extras }: { extras?: MovieExtras }) {
  if (!extras?.crew.length) return null;
  return (
    <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-3">
      {extras.crew.map((c) => (
        <div key={c.name + c.job} className="min-w-0">
          <dt className="text-[11px] uppercase tracking-[0.14em] text-fog">
            {c.job}
          </dt>
          <dd className="truncate font-semibold text-white/90">
            {c.id ? (
              <Link
                href={`/person/${c.id}`}
                className="underline decoration-white/20 underline-offset-4 transition hover:decoration-white"
              >
                {c.name}
              </Link>
            ) : (
              c.name
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Logos({ label, items }: { label: string; items: Provider[] }) {
  if (!items.length) return null;
  return (
    <div>
      <div className="mb-2 text-[11px] uppercase tracking-[0.14em] text-fog">
        {label}
      </div>
      <div className="flex flex-wrap gap-2">
        {items.map((p) => (
          <span
            key={p.name}
            title={p.name}
            className="flex items-center gap-2 rounded-xl border border-line bg-white/[0.04] py-1 pl-1 pr-3 text-xs font-medium text-white/85"
          >
            {p.logo ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={p.logo}
                alt=""
                className="h-7 w-7 rounded-lg"
                loading="lazy"
              />
            ) : (
              <span className="grid h-7 w-7 place-items-center rounded-lg bg-ink-4 text-[10px] font-bold">
                {initials(p.name)}
              </span>
            )}
            {p.name}
          </span>
        ))}
      </div>
    </div>
  );
}

export function WhereToWatch({
  extras,
  upcoming,
}: {
  extras?: MovieExtras;
  upcoming: boolean;
}) {
  const p = extras?.providers;
  if (!extras) return null;
  const any = !!p && p.stream.length + p.rent.length + p.buy.length > 0;
  return (
    <div className="mt-6 rounded-3xl border border-line bg-ink-2 p-5">
      <h3 className="text-xs font-bold uppercase tracking-[0.2em] text-fog">
        Where to watch{p?.region === "IN" ? " in India" : ""}
      </h3>
      {any ? (
        <div className="mt-4 space-y-4">
          <Logos label="Stream" items={p!.stream} />
          <Logos label="Rent" items={p!.rent} />
          <Logos label="Buy" items={p!.buy} />
          {p!.link && (
            <a
              href={p!.link}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1 text-[11px] text-fog hover:text-white"
            >
              Availability by JustWatch via TMDB{" "}
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      ) : (
        <p className="mt-3 text-sm text-fog">
          {upcoming
            ? "Not out yet. In theatres first; streaming news will show up here."
            : "Not on a streaming service in your region right now."}
        </p>
      )}
    </div>
  );
}

export function TrailerButton({
  extras,
  onPlay,
}: {
  extras?: MovieExtras;
  onPlay: () => void;
}) {
  if (!extras?.trailer) return null;
  return (
    <motion.button
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: 1, scale: 1 }}
      whileTap={{ scale: 0.85 }}
      onClick={onPlay}
      aria-label="Play trailer"
      className="grid h-12 w-12 shrink-0 place-items-center rounded-full border border-line-2 bg-white/5"
    >
      <Play className="h-5 w-5 fill-current" />
    </motion.button>
  );
}

export function TrailerSection({
  extras,
  onPlay,
}: {
  extras?: MovieExtras;
  onPlay: () => void;
}) {
  const t = extras?.trailer;
  if (!t) return null;
  return (
    <section className="px-5 md:px-10">
      <h2 className="mb-4 text-[1.6rem] font-bold">
        {t.type === "Teaser" ? "Teaser" : "Trailer"}
      </h2>
      <button
        onClick={onPlay}
        aria-label="Play trailer"
        className="group relative block aspect-video w-full overflow-hidden rounded-3xl border border-line md:max-w-3xl"
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={`https://i.ytimg.com/vi/${t.key}/hqdefault.jpg`}
          alt=""
          loading="lazy"
          className="h-full w-full object-cover transition duration-700 group-hover:scale-105"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/10 to-black/20" />
        <span className="absolute left-1/2 top-1/2 grid h-16 w-16 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white text-black shadow-2xl transition group-hover:scale-110 group-active:scale-95">
          <Play className="ml-1 h-7 w-7 fill-current" />
        </span>
        {t.name && (
          <span className="absolute bottom-4 left-4 right-4 line-clamp-1 text-left text-sm font-semibold text-white/90">
            {t.name}
          </span>
        )}
      </button>
    </section>
  );
}

export function TrailerModal({
  extras,
  open,
  onClose,
}: {
  extras?: MovieExtras;
  open: boolean;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", esc);
      document.body.style.overflow = prev;
    };
  }, [open, onClose]);
  const t = extras?.trailer;
  if (typeof document === "undefined" || !t) return null;
  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          role="dialog"
          aria-label="Trailer"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 z-[80] grid place-items-center bg-black/90 p-3 backdrop-blur-md md:p-10"
        >
          <motion.div
            initial={{ scale: 0.92, y: 20 }}
            animate={{ scale: 1, y: 0 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ type: "spring", damping: 26, stiffness: 300 }}
            onClick={(e) => e.stopPropagation()}
            className="relative aspect-video w-full max-w-5xl overflow-hidden rounded-2xl bg-black shadow-2xl ring-1 ring-white/10"
          >
            <iframe
              src={`https://www.youtube-nocookie.com/embed/${t.key}?autoplay=1&rel=0&playsinline=1`}
              title={t.name ?? "Trailer"}
              allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
              allowFullScreen
              className="h-full w-full"
            />
          </motion.div>
          <button
            onClick={onClose}
            aria-label="Close trailer"
            className="absolute right-4 top-4 grid h-11 w-11 place-items-center rounded-full bg-white/10 backdrop-blur transition hover:bg-white/20 md:right-8 md:top-8"
          >
            <X className="h-5 w-5" />
          </button>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}

export function CastRail({ extras }: { extras?: MovieExtras }) {
  if (!extras?.cast.length) return null;
  return (
    <section>
      <SectionHeader title="Cast" />
      <Rail>
        {extras.cast.map((c, i) => (
          <motion.div
            key={c.name + i}
            initial={{ opacity: 0, y: 12 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: Math.min(i, 8) * 0.04 }}
            className="w-[92px] shrink-0 text-center md:w-[110px]"
          >
            <PersonLink id={c.id}>
              <div className="mx-auto aspect-square w-full overflow-hidden rounded-full bg-ink-3 ring-1 ring-white/10 transition duration-300 group-hover:ring-white/40 group-active:scale-95">
                {c.photo ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={c.photo}
                    alt={c.name}
                    loading="lazy"
                    draggable={false}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className="grid h-full w-full place-items-center text-lg font-bold text-white/60">
                    {initials(c.name)}
                  </div>
                )}
              </div>
              <div className="mt-2 line-clamp-2 text-xs font-semibold leading-tight">
                {c.name}
              </div>
              {c.character && (
                <div className="mt-0.5 line-clamp-1 text-[11px] text-fog">
                  {c.character}
                </div>
              )}
            </PersonLink>
          </motion.div>
        ))}
      </Rail>
    </section>
  );
}

function PersonLink({
  id,
  children,
}: {
  id: number | null;
  children: React.ReactNode;
}) {
  if (!id) return <div>{children}</div>;
  return (
    <Link href={`/person/${id}`} className="group block outline-none">
      {children}
    </Link>
  );
}

// BookMyShow has no public per-film links, so this opens the city's "now showing" page.
const BMS_CITY = process.env.NEXT_PUBLIC_BMS_CITY ?? "bengaluru";
const cityName = BMS_CITY.split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join(" ");

export function BookTickets() {
  return (
    <motion.a
      href={`https://in.bookmyshow.com/explore/movies-${BMS_CITY}`}
      target="_blank"
      rel="noreferrer"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.25 }}
      whileTap={{ scale: 0.97 }}
      className="mt-3 flex items-center gap-3 rounded-2xl border border-[#f84464]/40 bg-[#f84464]/10 px-4 py-3 md:max-w-xl"
    >
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#f84464] text-white">
        <Ticket className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2 text-sm font-bold">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#f84464] opacity-75" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-[#f84464]" />
          </span>
          Book on BookMyShow
        </span>
        <span className="mt-0.5 block truncate text-xs text-fog">In cinemas now · opens {cityName} showtimes</span>
      </span>
      <ExternalLink className="h-4 w-4 shrink-0 text-fog" />
    </motion.a>
  );
}
