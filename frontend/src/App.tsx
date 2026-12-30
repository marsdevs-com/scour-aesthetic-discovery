import { useEffect, useState } from "react";
import {
  createSession, sendFeedback, nextBatch,
  type Stats, type Event,
} from "./api";
import SwipeDeck from "./components/SwipeDeck";
import Compare from "./components/Compare";
import Grid from "./components/Grid";
import Dashboard from "./components/Dashboard";

type Mode = "swipe" | "pair" | "grid";
const kFor = (m: Mode) => (m === "pair" ? 2 : m === "grid" ? 9 : 6);

const STAGE_HINT: Record<string, string> = {
  explore: "Exploring the full space of aesthetics to find your starting points.",
  refine: "Now honing in — each pick is chosen to learn the most about your taste.",
  exploit: "Dialed in. Showing you pieces that match what you love.",
};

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
    setSid(s.session_id!);
    setStats(s);
    setMode("grid");
    setPhase("discover");
    setBusy(false);
  }

  async function onComplete(events: Event[]) {
    if (!sid) return;
    setBusy(true);
    const s = await sendFeedback(sid, events, mode, kFor(mode));
    setStats(s);
    setBusy(false);
  }

  async function changeMode(m: Mode) {
    setMode(m);
    setBusy(true);
    const s = await nextBatch(sid, m, kFor(m));
    setStats(s);
    setBusy(false);
  }

  if (phase === "start") return <Start engine={engine} setEngine={setEngine} start={start} busy={busy} />;
  if (phase === "results") return <Dashboard sid={sid} onBack={() => setPhase("discover")} />;

  const batch = stats?.batch;
  const n = stats?.n_signals ?? 0;
  const pct = Math.min(100, (n / 26) * 100);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="px-5 py-3 flex items-center justify-between border-b border-sand">
        <div className="font-serif text-xl">Scour<span className="text-clay">.</span> <span className="text-ink/40 text-sm">aesthetic discovery</span></div>
        <div className="flex items-center gap-3">
          <button onClick={() => setShowDebug(!showDebug)} className="text-xs text-ink/40 hover:text-ink">
            {showDebug ? "hide" : "show"} internals
          </button>
          <button onClick={() => setPhase("results")} disabled={n < 3}
            className="px-4 py-1.5 rounded-full bg-ink text-paper text-sm disabled:opacity-30 hover:bg-clay transition">
            Reveal my aesthetic →
          </button>
        </div>
      </header>

      {/* progress */}
      <div className="px-5 pt-3">
        <div className="h-1.5 bg-sand rounded-full overflow-hidden">
          <div className="h-full bg-sage transition-all" style={{ width: `${pct}%` }} />
        </div>
        <div className="text-xs text-ink/50 mt-1">{STAGE_HINT[stats?.stage ?? "explore"] ?? ""}</div>
      </div>

      {/* mode tabs */}
      <div className="px-5 pt-3 flex gap-2">
        {(["grid", "swipe", "pair"] as Mode[]).map((m) => (
          <button key={m} onClick={() => changeMode(m)}
            className={`px-3 py-1 rounded-full text-sm capitalize ${mode === m ? "bg-ink text-paper" : "bg-sand text-ink/60"}`}>
            {m === "pair" ? "compare" : m}
          </button>
        ))}
      </div>

      <main className="flex-1 grid place-items-center p-6">
        {batch && (
          busy ? <div className="text-ink/40">thinking…</div>
          : mode === "swipe" ? <SwipeDeck key={batch.items.map((i) => i.id).join()} items={batch.items} onComplete={onComplete} />
          : mode === "pair" ? <Compare key={batch.items.map((i) => i.id).join()} items={batch.items} onComplete={onComplete} />
          : <Grid key={batch.items.map((i) => i.id).join()} items={batch.items} onComplete={onComplete} />
        )}
      </main>

      {showDebug && stats && (
        <div className="fixed bottom-3 right-3 bg-ink text-paper text-xs rounded-xl p-3 w-56 font-mono card-shadow">
          <div className="opacity-60 mb-1">engine internals</div>
          <div>engine: {stats.engine}</div>
          <div>stage: {stats.stage}</div>
          <div>signals: {stats.n_signals} (♥{stats.n_liked} ✕{stats.n_disliked})</div>
          <div>turns: {stats.turn}</div>
          <div className="opacity-60 mt-2 leading-snug">
            explore→refine→exploit auto-anneals as the posterior tightens
          </div>
        </div>
      )}
    </div>
  );
}

function Start({ engine, setEngine, start, busy }: {
  engine: string; setEngine: (s: string) => void; start: () => void; busy: boolean;
}) {
  return (
    <div className="min-h-screen grid place-items-center p-6">
      <div className="max-w-lg text-center space-y-6">
        <h1 className="font-serif text-4xl leading-tight">
          Discover your <span className="text-clay">aesthetic</span>,<br />one piece at a time.
        </h1>
        <p className="text-ink/60">
          No style quizzes. Just react to furniture — swipe, compare, pick favorites —
          and watch your taste profile take shape in real time.
        </p>
        <div className="flex items-center justify-center gap-2 text-sm">
          <span className="text-ink/40">engine:</span>
          {["hybrid", "rocchio", "bayesian"].map((e) => (
            <button key={e} onClick={() => setEngine(e)}
              className={`px-3 py-1 rounded-full capitalize ${engine === e ? "bg-ink text-paper" : "bg-sand text-ink/70"}`}>
              {e}
            </button>
          ))}
        </div>
        <button onClick={start} disabled={busy}
          className="px-8 py-3 rounded-full bg-ink text-paper text-lg hover:bg-clay transition disabled:opacity-40">
          {busy ? "…" : "Begin"}
        </button>
      </div>
    </div>
  );
}
