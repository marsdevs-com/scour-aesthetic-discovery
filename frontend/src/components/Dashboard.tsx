import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  getProfile, getRecs, editProfile, switchEngine,
  type Profile, type Item,
} from "../api";
import TasteMap from "./TasteMap";
import { ArrowLeft } from "../icons";

export default function Dashboard({ sid, onBack }: { sid: string; onBack: () => void }) {
  const [prof, setProf] = useState<Profile | null>(null);
  const [recs, setRecs] = useState<Item[]>([]);
  const [weights, setWeights] = useState<number[]>([]);
  const [engine, setEngine] = useState("hybrid");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    const [p, r] = await Promise.all([getProfile(sid), getRecs(sid, 12)]);
    setProf(p); setRecs(r.items); setWeights(p.facets.map(() => 1)); setLoading(false);
  }
  useEffect(() => { load(); }, [sid]);

  async function onEngine(name: string) { setEngine(name); await switchEngine(sid, name); await load(); }
  async function applyWeights(ws: number[]) { setWeights(ws); setRecs((await editProfile(sid, ws)).items); }

  if (loading || !prof)
    return <div className="min-h-screen grid place-items-center eyebrow text-mute">Reading your taste…</div>;

  const title = prof.summary_labels.slice(0, 3).map((l) => cap(l.label)).join(" · ");

  return (
    <div className="min-h-screen pb-20">
      <header className="px-7 h-16 flex items-center justify-between border-b border-line sticky top-0 bg-paper/90 backdrop-blur z-20">
        <button onClick={onBack} className="eyebrow flex items-center gap-2 hover:text-ink transition">
          <ArrowLeft size={15} /> Keep refining
        </button>
        <div className="flex items-center gap-3">
          <span className="eyebrow hidden sm:inline">Engine</span>
          <div className="inline-flex items-stretch border border-line bg-canvas">
            {["hybrid", "rocchio", "bayesian"].map((e, i) => (
              <button key={e} onClick={() => onEngine(e)}
                className={`px-3.5 h-8 text-[11px] tracking-eyebrow uppercase font-medium transition ${i > 0 ? "border-l border-line" : ""} ${engine === e ? "bg-ink text-paper" : "text-graphite hover:text-ink"}`}>
                {e}
              </button>
            ))}
          </div>
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-7">
        {/* hero */}
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}
          className="pt-12 pb-10 border-b border-line">
          <div className="eyebrow mb-4">Your aesthetic</div>
          <h1 className="font-display font-light text-ink leading-[1.08] text-[clamp(2.2rem,5vw,3.6rem)] max-w-3xl">
            {title}
          </h1>
          <div className="mt-6 flex flex-wrap gap-2">
            {prof.summary_labels.slice(0, 7).map((l, i) => (
              <span key={i} className="px-3 py-1.5 text-[11px] tracking-eyebrow uppercase border border-line text-graphite">{l.label}</span>
            ))}
          </div>
        </motion.div>

        <div className="grid md:grid-cols-5 gap-10 pt-10">
          {/* left column: the report */}
          <div className="md:col-span-2 space-y-8">
            <section>
              <div className="eyebrow mb-3">Taste map</div>
              <div className="frame rounded-xl2 p-3">
                <TasteMap map={prof.map} facets={prof.facets} />
              </div>
              <div className="flex gap-5 mt-3 eyebrow text-mute">
                <span className="flex items-center gap-1.5"><Dot c="#1B1A17" /> kept</span>
                <span className="flex items-center gap-1.5"><Ring c="#B4542E" /> passed</span>
                <span className="flex items-center gap-1.5"><Ring c="#1B1A17" dashed /> facet</span>
              </div>
            </section>

            <section className="grid grid-cols-2 gap-6">
              <Breakdown title="Materials" items={prof.materials} />
              <Breakdown title="Palette" items={prof.colors} />
            </section>
          </div>

          {/* right column: facets + recommendations */}
          <div className="md:col-span-3 space-y-10">
            <section>
              <div className="eyebrow mb-4">
                Aesthetic facets{prof.facets.length > 1 && ": you gravitate in more than one direction"}
              </div>
              <div className="space-y-3">
                {prof.facets.map((f, i) => (
                  <motion.div key={f.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.06 }}
                    className="frame rounded-xl2 p-4 flex gap-4 items-center">
                    <div className="flex gap-1.5">
                      {f.exemplars.slice(0, 3).map((e) => (
                        <img key={e.id} src={e.image} className="h-16 w-16 rounded-lg object-cover border border-line" />
                      ))}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="font-display text-lg capitalize text-ink leading-tight">
                        {f.labels.slice(0, 2).map((l) => l.label).join(", ")}
                      </div>
                      <div className="eyebrow text-mute mt-1 capitalize">
                        {f.types[0]?.name} · {f.materials[0]?.name} · {f.colors[0]?.name}
                      </div>
                      <input type="range" min={0} max={2} step={0.1} value={weights[i] ?? 1}
                        onChange={(e) => { const ws = [...weights]; ws[i] = parseFloat(e.target.value); applyWeights(ws); }}
                        className="w-full mt-3 accent-ink h-1" />
                    </div>
                    <div className="eyebrow text-mute tabular-nums w-9 text-right">{Math.round(f.weight * 100)}%</div>
                  </motion.div>
                ))}
              </div>
            </section>

            <section>
              <div className="flex items-baseline justify-between mb-4">
                <div className="eyebrow">Recommended for you</div>
                <div className="eyebrow text-mute">drag a facet to re-weight</div>
              </div>
              <div className="grid grid-cols-4 gap-3">
                {recs.map((it) => (
                  <motion.figure key={it.id} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                    className="group relative aspect-[4/5] rounded-xl2 overflow-hidden frame shadow-soft">
                    <img src={it.image} className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.04]" />
                    <figcaption className="absolute bottom-0 inset-x-0 p-2.5 bg-gradient-to-t from-ink/60 to-transparent
                      opacity-0 group-hover:opacity-100 transition">
                      <div className="eyebrow text-paper/85 capitalize">{it.style || it.type}</div>
                    </figcaption>
                  </motion.figure>
                ))}
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}

function Breakdown({ title, items }: { title: string; items: { name: string; count: number }[] }) {
  return (
    <div>
      <div className="eyebrow mb-3">{title}</div>
      <div className="flex flex-wrap gap-2">
        {items.map((c, i) => (
          <span key={i} className="px-2.5 py-1 text-sm bg-sand text-graphite capitalize">{c.name}</span>
        ))}
      </div>
    </div>
  );
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
const Dot = ({ c }: { c: string }) => <span className="inline-block h-2 w-2 rounded-full" style={{ background: c }} />;
const Ring = ({ c, dashed }: { c: string; dashed?: boolean }) => (
  <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ border: `1.2px ${dashed ? "dashed" : "solid"} ${c}` }} />
);
