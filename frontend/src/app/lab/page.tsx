"use client";

import { motion } from "framer-motion";
import { Database, FlaskConical, GitMerge, Layers, Scissors, Target } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";
import type { Metrics } from "@/lib/types";

const NAMES: Record<string, string> = {
  baseline: "Baseline (μ + bᵤ + bᵢ)",
  content: "Content-based (TF-IDF)",
  item_cf: "Item-based CF",
  user_cf: "User-based CF",
  svd: "SVD (matrix factorisation)",
  hybrid: "Weighted hybrid",
  hybrid_ranked: "Hybrid + affinity re-rank (served in app)",
};
// validated categorical slots (dark surface): blue, orange, aqua
const SERIES: Record<string, string> = { item_cf: "#338ced", user_cf: "#e76624", svd: "#00a888" };

const STEPS = [
  { icon: Database, t: "Data", d: "MovieLens: 100k ratings, 9.7k movies, 610 users + tags" },
  { icon: Scissors, t: "Preprocess", d: "Clean titles/genres, per-user 80/20 split, 10% validation" },
  { icon: Layers, t: "Features", d: "TF-IDF on genres, tags, decade; user–item residual matrix" },
  { icon: FlaskConical, t: "Models", d: "Content kNN, item CF, user CF, SVD (SGD)" },
  { icon: GitMerge, t: "Hybrid", d: "α·content + (1−α)·collaborative, α tuned on validation" },
  { icon: Target, t: "Evaluate", d: "RMSE, MAE, Precision@K, Recall@K, F1" },
];

export default function LabPage() {
  const { data: m } = useSWR<Metrics>("/metrics");
  if (!m) return <div className="px-5 pt-24 md:px-10"><div className="skeleton h-96 rounded-3xl" /></div>;
  const names = Object.keys(m.results);
  const rated = names.filter((n) => m.results[n].rmse != null);
  const best = rated.reduce((a, b) => (m.results[a].rmse! < m.results[b].rmse! ? a : b));
  const k = m.results[best].k;

  return (
    <div className="space-y-6 px-5 pt-20 md:px-10 md:pt-24">
      <div>
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.2em] text-brand-2">
          <FlaskConical className="h-4 w-4" /> Model Lab
        </div>
        <h1 className="mt-2 font-display text-3xl font-black uppercase leading-none md:text-5xl">How the AI performs</h1>
        <p className="mt-3 max-w-2xl text-sm text-fog">
          Offline evaluation on a held-out test set ({m.dataset.test.toLocaleString()} ratings never seen in training). Trained {m.trained_at.replace("T", " ")} in {m.train_seconds}s.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          { l: "Ratings", v: m.dataset.ratings.toLocaleString() },
          { l: "Movies", v: m.dataset.movies.toLocaleString() },
          { l: "Users", v: m.dataset.users.toLocaleString() },
          { l: "Matrix sparsity", v: `${(m.dataset.sparsity * 100).toFixed(1)}%` },
        ].map((s, i) => (
          <motion.div key={s.l} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }} className="rounded-2xl border border-line bg-ink-2 p-4">
            <div className="font-display text-2xl font-black">{s.v}</div>
            <div className="mt-1 text-xs text-fog">{s.l}</div>
          </motion.div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Rating-prediction error" sub="RMSE — lower is better">
          <Bars values={rated.map((n) => ({ key: n, label: NAMES[n], value: m.results[n].rmse! }))} highlight={best} domain={[0.8, 0.9]} />
        </Card>
        <Card title="Tuning the hybrid weight α" sub="Validation RMSE for each collaborative partner — lower is better">
          <AlphaChart m={m} />
        </Card>
      </div>

      <Card title={`Top-${k} recommendation quality`} sub="Two protocols: ranking each user's held-out movies (relevant ≥ 3.5★), and ranking the whole catalogue (relevant ≥ 4★)">
        <div className="no-scrollbar -mx-1 overflow-x-auto px-1">
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="border-b border-line text-left text-[11px] uppercase tracking-wider text-fog">
                <th className="py-2.5 pr-3 font-semibold">Model</th>
                <th className="px-2 text-right font-semibold">RMSE</th>
                <th className="px-2 text-right font-semibold">MAE</th>
                <th className="px-2 text-right font-semibold">P@{k}</th>
                <th className="px-2 text-right font-semibold">R@{k}</th>
                <th className="px-2 text-right font-semibold">F1@{k}</th>
                <th className="px-2 text-right font-semibold">Catalogue P@{k}</th>
                <th className="pl-2 text-right font-semibold">Catalogue R@{k}</th>
              </tr>
            </thead>
            <tbody>
              {names.map((n) => {
                const r = m.results[n];
                const f = (v: number | null | undefined, d: number) => (v == null ? "—" : v.toFixed(d));
                return (
                  <tr key={n} className={`border-b border-line/60 tabular-nums ${n.startsWith("hybrid") ? "bg-white/[0.04] font-semibold" : ""}`}>
                    <td className="py-2.5 pr-3">{NAMES[n]}</td>
                    <td className="px-2 text-right">{f(r.rmse, 4)}</td>
                    <td className="px-2 text-right">{f(r.mae, 4)}</td>
                    <td className="px-2 text-right">{f(r.test_items?.precision, 3)}</td>
                    <td className="px-2 text-right">{f(r.test_items?.recall, 3)}</td>
                    <td className="px-2 text-right">{f(r.test_items?.f1, 3)}</td>
                    <td className="px-2 text-right">{f(r.catalog.precision, 3)}</td>
                    <td className="pl-2 text-right">{f(r.catalog.recall, 3)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-fog">
          Chosen configuration: α = {m.tuning.alpha} with {NAMES[m.tuning.collaborative]} as the collaborative component. The app serves the hybrid re-ranked by neighbourhood affinity (last row): it produces a ranking score rather than a rating, so only the catalogue metrics apply, and it roughly doubles catalogue precision.
        </p>
      </Card>

      <Card title="Pipeline" sub="From raw ratings to your top-N list">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {STEPS.map((s, i) => (
            <motion.div key={s.t} initial={{ opacity: 0, y: 10 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.05 }} className="flex gap-3 rounded-2xl bg-white/[0.03] p-4">
              <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white/[0.06]">
                <s.icon className="h-5 w-5" />
              </div>
              <div>
                <div className="text-sm font-semibold">
                  {i + 1}. {s.t}
                </div>
                <div className="mt-0.5 text-xs leading-relaxed text-fog">{s.d}</div>
              </div>
            </motion.div>
          ))}
        </div>
      </Card>
    </div>
  );
}

function Card({ title, sub, children }: { title: string; sub?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-line bg-ink-2 p-5 md:p-6">
      <h2 className="text-lg font-bold">{title}</h2>
      {sub && <p className="mt-0.5 text-xs text-fog">{sub}</p>}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function Bars({ values, highlight, domain }: { values: { key: string; label: string; value: number }[]; highlight: string; domain: [number, number] }) {
  const [hover, setHover] = useState<string | null>(null);
  const lo = Math.min(domain[0], ...values.map((v) => v.value)) - 0.005;
  const hi = Math.max(domain[1], ...values.map((v) => v.value));
  return (
    <div className="space-y-2.5" role="list">
      {values.map((v, i) => {
        const w = ((v.value - lo) / (hi - lo)) * 100;
        const on = v.key === highlight;
        return (
          <div key={v.key} role="listitem" className="group flex items-center gap-3 text-xs" onPointerEnter={() => setHover(v.key)} onPointerLeave={() => setHover(null)}>
            <span className={`w-28 shrink-0 truncate sm:w-44 ${on ? "font-semibold text-white" : "text-white/75"}`}>{v.label}</span>
            <div className="relative h-5 flex-1">
              <motion.div
                className="h-full rounded-r-[4px]"
                style={{ background: on ? "#338ced" : "rgb(255 255 255 / 0.28)", opacity: hover && hover !== v.key ? 0.5 : 1 }}
                initial={{ width: 0 }}
                whileInView={{ width: `${w}%` }}
                viewport={{ once: true }}
                transition={{ duration: 0.9, delay: i * 0.06, ease: [0.16, 1, 0.3, 1] }}
              />
            </div>
            <span className={`w-14 text-right tabular-nums ${on ? "font-semibold text-white" : "text-fog"}`}>{v.value.toFixed(4)}</span>
          </div>
        );
      })}
      <p className="pt-1 text-[11px] text-fog-2">Axis starts at {lo.toFixed(2)} to make differences visible.</p>
    </div>
  );
}

function AlphaChart({ m }: { m: Metrics }) {
  const { alphas, curves, alpha, collaborative } = m.tuning;
  const [hi, setHi] = useState<number | null>(null);
  const W = 520, H = 240, P = { l: 44, r: 24, t: 12, b: 32 };
  const all = Object.values(curves).flat();
  const ymin = Math.min(...all), ymax = Math.max(...all);
  const pad = (ymax - ymin) * 0.08;
  const x = (a: number) => P.l + a * (W - P.l - P.r);
  const y = (v: number) => P.t + (1 - (v - (ymin - pad)) / (ymax + pad - (ymin - pad))) * (H - P.t - P.b);
  const ticks = Array.from({ length: 4 }, (_, i) => ymin - pad + ((ymax + pad - (ymin - pad)) * i) / 3);
  const chosenIdx = alphas.indexOf(alpha);

  return (
    <div className="relative">
      <div className="mb-3 flex flex-wrap gap-4 text-xs text-white/80">
        {Object.keys(curves).map((c) => (
          <span key={c} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4 rounded" style={{ background: SERIES[c] }} /> {NAMES[c].split(" (")[0]}
          </span>
        ))}
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full touch-none"
        role="img"
        aria-label="Validation RMSE versus alpha"
        onPointerMove={(e) => {
          const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const a = (((e.clientX - r.left) / r.width) * W - P.l) / (W - P.l - P.r);
          setHi(Math.max(0, Math.min(alphas.length - 1, Math.round(a * (alphas.length - 1)))));
        }}
        onPointerLeave={() => setHi(null)}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} stroke="rgb(255 255 255 / 0.07)" />
            <text x={P.l - 8} y={y(t) + 4} textAnchor="end" className="fill-fog-2 text-[10px]">{t.toFixed(3)}</text>
          </g>
        ))}
        {[0, 0.25, 0.5, 0.75, 1].map((a) => (
          <text key={a} x={x(a)} y={H - 10} textAnchor="middle" className="fill-fog-2 text-[10px]">{a}</text>
        ))}
        <text x={P.l} y={H - 10} dx={-30} className="fill-fog-2 text-[10px]">α →</text>
        <line x1={x(alpha)} x2={x(alpha)} y1={P.t} y2={H - P.b} stroke="rgb(255 255 255 / 0.3)" strokeDasharray="3 4" />
        {Object.entries(curves).map(([c, vals]) => (
          <g key={c}>
            <motion.path
              d={vals.map((v, i) => `${i ? "L" : "M"}${x(alphas[i])},${y(v)}`).join(" ")}
              fill="none"
              stroke={SERIES[c]}
              strokeWidth={2}
              strokeLinejoin="round"
              initial={{ pathLength: 0 }}
              whileInView={{ pathLength: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 1.4, ease: "easeInOut" }}
            />
          </g>
        ))}
        <circle cx={x(alpha)} cy={y(curves[collaborative][chosenIdx])} r={5} fill={SERIES[collaborative]} stroke="#111114" strokeWidth={2} />
        {hi != null && (
          <g>
            <line x1={x(alphas[hi])} x2={x(alphas[hi])} y1={P.t} y2={H - P.b} stroke="rgb(255 255 255 / 0.5)" />
            {Object.entries(curves).map(([c, vals]) => (
              <circle key={c} cx={x(alphas[hi])} cy={y(vals[hi])} r={4} fill={SERIES[c]} stroke="#111114" strokeWidth={2} />
            ))}
          </g>
        )}
      </svg>
      {hi != null && (
        <div className="pointer-events-none absolute right-2 top-8 rounded-xl border border-line-2 bg-ink-3/95 px-3 py-2 text-[11px] shadow-xl backdrop-blur">
          <div className="mb-1 font-semibold text-white">α = {alphas[hi]}</div>
          {Object.entries(curves).map(([c, vals]) => (
            <div key={c} className="flex items-center justify-between gap-4 text-white/85">
              <span className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full" style={{ background: SERIES[c] }} /> {NAMES[c].split(" (")[0]}
              </span>
              <span className="tabular-nums">{vals[hi].toFixed(4)}</span>
            </div>
          ))}
        </div>
      )}
      <p className="mt-2 text-[11px] text-fog-2">
        Dashed line: chosen α = {alpha}. α = 0 is pure collaborative, α = 1 pure content.
      </p>
    </div>
  );
}
