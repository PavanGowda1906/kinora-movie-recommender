"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useState } from "react";

type T = { id: number; text: string };
let push: ((t: string) => void) | null = null;

export function toast(text: string) {
  push?.(text);
}

export function Toaster() {
  const [items, setItems] = useState<T[]>([]);
  useEffect(() => {
    push = (text) => {
      const id = Date.now() + Math.random();
      setItems((xs) => [...xs.slice(-2), { id, text }]);
      setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 3200);
    };
    return () => {
      push = null;
    };
  }, []);
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-[calc(6rem+var(--safe-bottom))] z-[100] flex flex-col items-center gap-2 px-4 md:bottom-8">
      <AnimatePresence>
        {items.map((t) => (
          <motion.div
            key={t.id}
            layout
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.95 }}
            transition={{ type: "spring", stiffness: 420, damping: 32 }}
            className="pointer-events-auto max-w-sm rounded-2xl border border-line-2 bg-ink-3/90 px-4 py-3 text-sm text-white shadow-2xl backdrop-blur-xl"
          >
            {t.text}
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
