import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  createSession, sendFeedback, nextBatch,
  type Stats, type Event,
} from "./api";
import SwipeDeck from "./components/SwipeDeck";
import Compare from "./components/Compare";
import Grid from "./components/Grid";
import Dashboard from "./components/Dashboard";
import { ArrowRight } from "./icons";

type Mode = "swipe" | "pair" | "grid";
const kFor = (m: Mode) => (m === "pair" ? 2 : m === "grid" ? 9 : 6);

const STAGE: Record<string, { n: string; label: string; hint: string }> = {
  explore: { n: "01", label: "Explore", hint: "Mapping the full space of aesthetics to find your starting points." },
  refine: { n: "02", label: "Refine", hint: "Honing in. Each piece is chosen to learn the most about your taste." },
  exploit: { n: "03", label: "Attune", hint: "Dialed in. Surfacing pieces that match what you gravitate toward." },
};
const ENGINES = ["hybrid", "rocchio", "bayesian"];

function Logo() {
  return (
    <div className="flex items-center gap-4">
      <img src="/scour-logo.svg" alt="Scour" className="h-6 w-auto" />
      <span className="hidden sm:block h-5 w-px bg-line" />
      <span className="eyebrow hidden sm:inline">Aesthetic Discovery</span>
    </div>
  );
}

function Tabs<T extends string>({ value, options, onChange }: {
  value: T; options: { v: T; label: string }[]; onChange: (v: T) => void;
}) {
  return (
    <div className="inline-flex items-stretch border border-line bg-canvas">
      {options.map((o, i) => (
        <button key={o.v} onClick={() => onChange(o.v)}
          className={`px-4 h-9 text-[11px] tracking-eyebrow uppercase font-medium transition ${i > 0 ? "border-l border-line" : ""} ${
            value === o.v ? "bg-ink text-paper" : "text-graphite hover:text-ink"
          }`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export default function App() {
  const [phase, setPhase] = useState<"start" | "discover" | "results">("start");
  const [engine, setEngine] = useState("hybrid");
  const [mode, setMode] = useState<Mode>("grid");
  const [sid, setSid] = useState("");
  const [stats, setStats] = useState<Stats | null>(null);
  const [busy, setBusy] = useState(false);
  const [showDebug, setShowDebug] = useState(false);

  async function start() {
    setBusy(true);
    const s = await createSession(engine, "grid", 9);
    setSid(s.session_id!); setStats(s); setMode("grid"); setPhase("discover"); setBusy(false);
  }
  async function onComplete(events: Event[]) {
    if (!sid) return;
    setBusy(true); setStats(await sendFeedback(sid, events, mode, kFor(mode))); setBusy(false);
  }
  async function changeMode(m: Mode) {
    setMode(m); setBusy(true); setStats(await nextBatch(sid, m, kFor(m))); setBusy(false);
  }

  if (phase === "start") return <Start engine={engine} setEngine={setEngine} start={start} busy={busy} />;
  if (phase === "results") return <Dashboard sid={sid} onBack={() => setPhase("discover")} />;

  const batch = stats?.batch;
  const n = stats?.n_signals ?? 0;
  const pct = Math.min(100, (n / 26) * 100);
  const stage = STAGE[stats?.stage ?? "explore"] ?? STAGE.explore;

  return (
    <div className="min-h-screen flex flex-col">
      <header className="px-8 h-[72px] flex items-center justify-between border-b border-line bg-canvas">
        <Logo />
        <div className="flex items-center gap-6">
          <button onClick={() => setShowDebug(!showDebug)} className="eyebrow hover:text-ink transition">
            {showDebug ? "Hide" : "Show"} internals
          </button>
          <button onClick={() => setPhase("results")} disabled={n < 3}
            className="btn-ink px-6 h-11 flex items-center gap-3 disabled:opacity-25">
            Reveal my aesthetic <ArrowRight size={15} />
          </button>
        </div>
      </header>

      <div className="px-8 pt-7">
        <div className="flex items-baseline gap-3 mb-3">
          <span className="font-display text-ink text-lg leading-none">{stage.n}</span>
          <span className="eyebrow text-ink">{stage.label}</span>
          <span className="text-sm text-graphite ml-1">{stage.hint}</span>
        </div>
        <div className="h-px bg-line relative">
          <motion.div className="absolute left-0 top-0 h-px bg-accent"
            animate={{ width: `${pct}%` }} transition={{ type: "spring", stiffness: 120, damping: 24 }} />
        </div>
      </div>

      <div className="px-8 pt-5">
        <Tabs value={mode} onChange={changeMode}
          options={[{ v: "grid", label: "Grid" }, { v: "swipe", label: "Swipe" }, { v: "pair", label: "Compare" }]} />
      </div>

      <main className="flex-1 grid place-items-center px-6 py-10">
        <AnimatePresence mode="wait">
          {batch && !busy && (
            <motion.div key={`${mode}-${batch.items.map((i) => i.id).join()}`}
              initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
              transition={{ duration: 0.35, ease: [0.2, 0.8, 0.2, 1] }}>
              {mode === "swipe" ? <SwipeDeck items={batch.items} onComplete={onComplete} />
                : mode === "pair" ? <Compare items={batch.items} onComplete={onComplete} />
                : <Grid items={batch.items} onComplete={onComplete} />}
            </motion.div>
          )}
          {busy && <motion.div key="busy" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="eyebrow">Composing…</motion.div>}
        </AnimatePresence>
      </main>

      <AnimatePresence>
        {showDebug && stats && (
          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 10 }}
            className="fixed bottom-6 right-6 bg-ink text-paper/90 p-5 w-60 shadow-lift">
            <div className="eyebrow text-paper/40 mb-3">Engine internals</div>
            <Row k="engine" v={stats.engine} />
            <Row k="stage" v={stats.stage} />
            <Row k="signals" v={`${stats.n_signals}  +${stats.n_liked} /${stats.n_disliked}`} />
            <Row k="turns" v={String(stats.turn)} />
            <div className="text-[11px] text-paper/40 mt-3 leading-snug normal-case tracking-normal">
              explore, refine, attune: auto-annealing as the posterior tightens.
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between gap-3 text-[12px] font-sans tabular-nums py-1 uppercase tracking-wide">
      <span className="text-paper/40">{k}</span>
      <span className="text-paper/90">{v}</span>
    </div>
  );
}

function Start({ engine, setEngine, start, busy }: {
  engine: string; setEngine: (s: string) => void; start: () => void; busy: boolean;
}) {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="px-8 h-[72px] flex items-center border-b border-line bg-canvas"><Logo /></header>
      <div className="flex-1 grid place-items-center px-6">
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1] }} className="max-w-2xl w-full text-center">
          <div className="eyebrow mb-7">A visual way to find your taste</div>
          <h1 className="font-display text-ink leading-[1.06] text-[clamp(2.6rem,6vw,4.4rem)]">
            Discover your <span className="italic text-accent">aesthetic</span>,
            <br />one piece at a time.
          </h1>
          <p className="mt-8 text-graphite text-[17px] leading-relaxed max-w-xl mx-auto">
            No style quizzes, no categories to pick. Simply react to furniture:
            swipe, compare, choose favorites, and watch an articulate taste profile
            take shape in real time.
          </p>

          <div className="mt-11 flex flex-col items-center gap-6">
            <div className="flex items-center gap-3">
              <span className="eyebrow">Engine</span>
              <Tabs value={engine} onChange={setEngine}
                options={ENGINES.map((e) => ({ v: e, label: e }))} />
            </div>
            <button onClick={start} disabled={busy}
              className="btn-taupe px-9 h-13 py-4 flex items-center gap-3 disabled:opacity-40">
              {busy ? "One moment" : "Begin"} <ArrowRight size={17} />
            </button>
          </div>
        </motion.div>
      </div>
      <footer className="px-8 h-14 flex items-center justify-between border-t border-line">
        <span className="eyebrow">CLIP · DINOv2 · active preference learning</span>
        <span className="eyebrow">Scour · a search engine for design</span>
      </footer>
    </div>
  );
}
