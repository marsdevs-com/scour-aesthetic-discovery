import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  getProfile, getRecs, editProfile, switchEngine,
  type Profile, type Item,
} from "../api";
import TasteMap from "./TasteMap";

function Chips({ items }: { items: { name?: string; label?: string; count?: number }[] }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((c, i) => (
        <span key={i} className="px-2 py-0.5 text-xs rounded-full bg-sand text-ink/80 capitalize">
          {c.label ?? c.name}
        </span>
      ))}
    </div>
  );
}

export default function Dashboard({ sid, onBack }: { sid: string; onBack: () => void }) {
  const [prof, setProf] = useState<Profile | null>(null);
  const [recs, setRecs] = useState<Item[]>([]);
  const [weights, setWeights] = useState<number[]>([]);
  const [engine, setEngine] = useState("hybrid");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    const [p, r] = await Promise.all([getProfile(sid), getRecs(sid, 12)]);
    setProf(p);
    setRecs(r.items);
    setWeights(p.facets.map((f) => 1));
    setLoading(false);
  }
  useEffect(() => { load(); }, [sid]);

  async function onEngine(name: string) {
    setEngine(name);
    await switchEngine(sid, name);
    await load();
  }

  async function applyWeights(ws: number[]) {
    setWeights(ws);
    const r = await editProfile(sid, ws);
    setRecs(r.items);
  }

  if (loading || !prof) return <div className="text-ink/50 py-20 text-center">Reading your taste…</div>;

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <div className="flex items-center justify-between mb-6">
        <button onClick={onBack} className="text-sm text-ink/60 hover:text-ink">← keep refining</button>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-ink/50">recommendation engine:</span>
          {["hybrid", "rocchio", "bayesian"].map((e) => (
            <button key={e} onClick={() => onEngine(e)}
              className={`px-2.5 py-1 rounded-full capitalize ${engine === e ? "bg-ink text-paper" : "bg-sand text-ink/70"}`}>
              {e}
            </button>
          ))}
        </div>
      </div>

      <div className="grid md:grid-cols-5 gap-6">
        {/* left: profile */}
        <div className="md:col-span-2 space-y-5">
          <div>
            <div className="text-xs uppercase tracking-wider text-ink/40 mb-1">Your aesthetic</div>
            <h2 className="font-serif text-2xl capitalize leading-tight">
              {prof.summary_labels.slice(0, 3).map((l) => l.label).join(" · ")}
            </h2>
            <div className="mt-2"><Chips items={prof.summary_labels.slice(0, 7)} /></div>
          </div>

          <div className="rounded-xl bg-white card-shadow p-3">
            <div className="text-xs uppercase tracking-wider text-ink/40 mb-2">Taste map</div>
            <TasteMap map={prof.map} facets={prof.facets} />
            <div className="flex gap-4 mt-2 text-[10px] text-ink/50">
              <span>● <span className="text-sage">loved</span></span>
              <span>● <span className="text-clay">passed</span></span>
              <span>○ facet</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm">
            <div><div className="text-xs text-ink/40 mb-1">Materials</div><Chips items={prof.materials} /></div>
            <div><div className="text-xs text-ink/40 mb-1">Palette</div><Chips items={prof.colors} /></div>
          </div>
        </div>

        {/* right: facets + recs */}
        <div className="md:col-span-3 space-y-5">
          <div>
            <div className="text-xs uppercase tracking-wider text-ink/40 mb-2">
              Aesthetic facets {prof.facets.length > 1 && "— you gravitate to more than one direction"}
            </div>
            <div className="space-y-3">
              {prof.facets.map((f, i) => (
                <div key={f.id} className="rounded-xl bg-white card-shadow p-3 flex gap-3 items-center">
                  <div className="flex gap-1">
                    {f.exemplars.slice(0, 3).map((e) => (
                      <img key={e.id} src={e.image} className="h-14 w-14 rounded-lg object-cover" />
                    ))}
                  </div>
                  <div className="flex-1">
                    <div className="font-serif capitalize">{f.labels.slice(0, 2).map((l) => l.label).join(", ")}</div>
                    <div className="text-xs text-ink/50 capitalize">
                      {f.types[0]?.name} · {f.materials[0]?.name} · {f.colors[0]?.name}
                    </div>
                    <input type="range" min={0} max={2} step={0.1} value={weights[i] ?? 1}
                      onChange={(e) => {
                        const ws = [...weights]; ws[i] = parseFloat(e.target.value); applyWeights(ws);
                      }}
                      className="w-full mt-1 accent-clay" />
                  </div>
                  <div className="text-xs text-ink/40 w-10 text-right">{Math.round(f.weight * 100)}%</div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <div className="text-xs uppercase tracking-wider text-ink/40 mb-2">Recommended for you</div>
            <div className="grid grid-cols-4 gap-2">
              {recs.map((it) => (
                <motion.div key={it.id} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                  className="relative aspect-square rounded-lg overflow-hidden bg-white card-shadow">
                  <img src={it.image} className="h-full w-full object-cover" />
                  <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/60 to-transparent p-1.5 text-white text-[10px] capitalize">
                    {it.style || it.type}
                  </div>
                </motion.div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
