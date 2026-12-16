"use client";

import { AnimatePresence, motion, useMotionValueEvent, useScroll } from "framer-motion";
import { Bell, Bookmark, CalendarDays, Compass, FlaskConical, LayoutGrid, MoreVertical, Search, Sparkles, User } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Logo } from "./Logo";
import { toast } from "@/lib/toast";

export const TABS = [
  { href: "/", label: "Explore", icon: Compass },
  { href: "/upcoming", label: "Upcoming", icon: CalendarDays },
  { href: "/for-you", label: "For You", icon: Sparkles },
  { href: "/watchlist", label: "Watchlist", icon: Bookmark },
  { href: "/profile", label: "Profile", icon: User },
];

function isActive(path: string, href: string) {
  return href === "/" ? path === "/" : path.startsWith(href);
}

export function TopBar() {
  const path = usePathname();
  const { scrollY } = useScroll();
  const [hidden, setHidden] = useState(false);
  const [solid, setSolid] = useState(false);
  const [menu, setMenu] = useState(false);

  useMotionValueEvent(scrollY, "change", (y) => {
    const prev = scrollY.getPrevious() ?? 0;
    setSolid(y > 24);
    setHidden(y > 140 && y > prev + 4 ? true : y < prev - 4 ? false : hidden);
  });

  return (
    <motion.header
      animate={{ y: hidden && !menu ? -88 : 0 }}
      transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
      className="fixed inset-x-0 top-0 z-50"
    >
      <div
        className={`flex h-16 items-center justify-between px-5 transition-[background,border-color] duration-500 md:h-[72px] md:px-10 ${
          solid ? "border-b border-line bg-ink/80 backdrop-blur-xl" : "border-b border-transparent bg-gradient-to-b from-black/70 to-transparent"
        }`}
      >
        <Link href="/" aria-label="Home" className="transition-opacity active:opacity-70">
          <Logo />
        </Link>

        <nav className="hidden items-center gap-1 md:flex">
          {TABS.map((t) => {
            const active = isActive(path, t.href);
            return (
              <Link key={t.href} href={t.href} className="relative rounded-full px-4 py-2 text-sm font-medium text-fog transition-colors hover:text-white">
                {active && (
                  <motion.span layoutId="top-pill" className="absolute inset-0 rounded-full bg-white/10" transition={{ type: "spring", stiffness: 500, damping: 40 }} />
                )}
                <span className={`relative ${active ? "text-white" : ""}`}>{t.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-1 text-white/90">
          <IconLink href="/search" label="Search"><Search className="h-[22px] w-[22px]" /></IconLink>
          <button aria-label="Notifications" onClick={() => toast("You're all caught up 🎬")} className="relative grid h-11 w-11 place-items-center rounded-full transition hover:bg-white/10 active:scale-90">
            <Bell className="h-[22px] w-[22px]" />
            <span className="absolute right-3 top-3 h-2 w-2 rounded-full bg-brand ring-2 ring-ink" />
          </button>
          <IconLink href="/genres" label="Genres"><LayoutGrid className="h-[22px] w-[22px]" /></IconLink>
          <div className="relative">
            <button aria-label="More" onClick={() => setMenu((m) => !m)} className="grid h-11 w-11 place-items-center rounded-full transition hover:bg-white/10 active:scale-90">
              <MoreVertical className="h-[22px] w-[22px]" />
            </button>
            <AnimatePresence>
              {menu && (
                <>
                  <div className="fixed inset-0" onClick={() => setMenu(false)} />
                  <motion.div
                    initial={{ opacity: 0, scale: 0.92, y: -6 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.95, y: -4 }}
                    transition={{ duration: 0.18 }}
                    className="absolute right-0 top-12 w-56 origin-top-right overflow-hidden rounded-2xl border border-line-2 bg-ink-3/95 p-1.5 shadow-2xl backdrop-blur-xl"
                  >
                    {[
                      { href: "/lab", label: "Model Lab", icon: FlaskConical },
                      { href: "/onboarding", label: "Tune my taste", icon: Sparkles },
                      { href: "/genres", label: "Browse genres", icon: LayoutGrid },
                    ].map((m) => (
                      <Link key={m.href} href={m.href} onClick={() => setMenu(false)} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-white/90 hover:bg-white/10">
                        <m.icon className="h-4 w-4 text-fog" /> {m.label}
                      </Link>
                    ))}
                  </motion.div>
                </>
              )}
            </AnimatePresence>
          </div>
        </div>
      </div>
    </motion.header>
  );
}

function IconLink({ href, label, children }: { href: string; label: string; children: React.ReactNode }) {
  return (
    <Link href={href} aria-label={label} className="grid h-11 w-11 place-items-center rounded-full transition hover:bg-white/10 active:scale-90">
      {children}
    </Link>
  );
}

export function BottomNav() {
  const path = usePathname();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-50 border-t border-line bg-ink/85 pb-[var(--safe-bottom)] backdrop-blur-xl md:hidden">
      <ul className="mx-auto flex max-w-lg items-stretch justify-around">
        {TABS.map((t) => {
          const active = isActive(path, t.href);
          const Icon = t.icon;
          return (
            <li key={t.href} className="flex-1">
              <Link href={t.href} aria-label={t.label} className="relative flex h-16 flex-col items-center justify-center gap-1">
                {active && (
                  <motion.span
                    layoutId="tab-glow"
                    className="absolute top-0 h-[3px] w-8 rounded-b-full bg-gradient-to-r from-brand to-brand-2"
                    transition={{ type: "spring", stiffness: 500, damping: 38 }}
                  />
                )}
                <motion.span whileTap={{ scale: 0.82 }} className={`transition-colors ${active ? "text-white" : "text-fog-2"}`}>
                  <Icon className="h-[26px] w-[26px]" strokeWidth={active ? 2.3 : 1.8} />
                </motion.span>
                <span className={`text-[10px] font-medium tracking-wide ${active ? "text-white" : "text-fog-2"}`}>{t.label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
