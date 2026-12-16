"use client";

import { AnimatePresence, motion, useDragControls } from "framer-motion";
import { Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useActions } from "@/lib/hooks";
import { VERDICTS, verdictFor } from "@/lib/rating";
import { toast } from "@/lib/toast";

type Props = {
  open: boolean;
  onClose: () => void;
  movie: { id: number; title: string };
  current?: { rating: number; review: string | null } | null;
};

export function RateSheet(props: Props) {
  return <AnimatePresence>{props.open && <Sheet {...props} />}</AnimatePresence>;
}

function Sheet({ open, onClose, movie, current }: Props) {
  const { rate, unrate } = useActions();
  const [value, setValue] = useState<number | null>(current?.rating ?? null);
  const [review, setReview] = useState(current?.review ?? "");
  const [saving, setSaving] = useState(false);
  const drag = useDragControls();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open, onClose]);

  const active = verdictFor(value);

  const save = async () => {
    if (value == null) return;
    setSaving(true);
    try {
      await rate(movie.id, value, review);
      toast(`${active?.emoji} Rated “${movie.title}” — ${active?.label}. Your picks just updated.`);
      onClose();
    } catch {
      toast("Couldn't save your rating. Is the server running?");
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    await unrate(movie.id);
    toast("Rating removed");
    onClose();
  };

  return (
    <>
      {open && (
        <div className="fixed inset-0 z-[80] flex items-end justify-center md:items-center">
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onClose} />
          <motion.div
            role="dialog"
            aria-label={`Rate ${movie.title}`}
            initial={{ y: "100%" }}
            animate={{ y: 0 }}
            exit={{ y: "100%" }}
            transition={{ type: "spring", stiffness: 380, damping: 38 }}
            drag="y"
            dragListener={false}
            dragControls={drag}
            dragConstraints={{ top: 0, bottom: 0 }}
            dragElastic={{ top: 0, bottom: 0.6 }}
            onDragEnd={(_, i) => (i.offset.y > 120 || i.velocity.y > 600) && onClose()}
            className="relative w-full max-w-lg rounded-t-[28px] border border-line-2 bg-ink-2 px-5 pb-[calc(1.5rem+var(--safe-bottom))] pt-3 shadow-2xl md:rounded-[28px] md:pb-6"
          >
            <div onPointerDown={(e) => drag.start(e)} className="-mx-5 -mt-3 mb-1 flex cursor-grab touch-none justify-center pb-3 pt-3 md:hidden">
              <div className="h-1.5 w-12 rounded-full bg-white/20" />
            </div>
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="text-xs font-semibold uppercase tracking-[0.2em] text-fog">Your verdict</div>
                <div className="mt-1 line-clamp-1 text-xl font-bold">{movie.title}</div>
              </div>
              <button onClick={onClose} aria-label="Close" className="grid h-9 w-9 place-items-center rounded-full bg-white/10 transition hover:bg-white/20">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-5 grid grid-cols-4 gap-2.5">
              {VERDICTS.map((v) => {
                const on = active?.key === v.key;
                return (
                  <motion.button
                    key={v.key}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => setValue(v.value)}
                    className="relative flex flex-col items-center gap-1.5 overflow-hidden rounded-2xl border px-1 py-4 transition-colors"
                    style={{ borderColor: on ? v.color : "rgb(255 255 255 / 0.08)", background: on ? `color-mix(in oklab, ${v.color} 18%, transparent)` : "rgb(255 255 255 / 0.03)" }}
                  >
                    <motion.span animate={on ? { scale: [1, 1.45, 1.15], rotate: [0, -12, 0] } : { scale: 1 }} transition={{ duration: 0.45 }} className="text-[1.75rem]">
                      {v.emoji}
                    </motion.span>
                    <span className="text-[12px] font-bold" style={{ color: on ? v.color : "white" }}>
                      {v.label}
                    </span>
                    <span className="text-[10px] leading-tight text-fog">{v.blurb}</span>
                  </motion.button>
                );
              })}
            </div>

            <div className="mt-4 flex items-center justify-between text-xs text-fog">
              <span>Fine-tune</span>
              <span className="font-semibold text-white">{value != null ? `${value.toFixed(1)} / 5` : "—"}</span>
            </div>
            <input
              type="range"
              min={0.5}
              max={5}
              step={0.5}
              value={value ?? 3}
              onChange={(e) => setValue(parseFloat(e.target.value))}
              className="alpha mt-2 w-full"
              aria-label="Exact rating"
            />

            <textarea
              value={review}
              onChange={(e) => setReview(e.target.value)}
              maxLength={1000}
              rows={3}
              placeholder="Add a quick take (optional)…"
              className="mt-5 w-full resize-none rounded-2xl border border-line bg-ink-3 px-4 py-3 text-sm outline-none transition placeholder:text-fog-2 focus:border-white/30"
            />

            <div className="mt-4 flex gap-2.5">
              {current && (
                <button onClick={remove} className="grid h-12 w-12 place-items-center rounded-full border border-line-2 text-fog transition hover:text-pass" aria-label="Remove rating">
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
              <button
                disabled={value == null || saving}
                onClick={save}
                className="h-12 flex-1 rounded-full bg-white text-sm font-bold text-black transition enabled:active:scale-[0.98] disabled:opacity-40"
              >
                {saving ? "Saving…" : current ? "Update verdict" : "Submit verdict"}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </>
  );
}
