import { useState } from "react";
import { motion } from "framer-motion";
import type { Item, Event } from "../api";
import { Check, ArrowRight } from "../icons";

export default function Grid({
  items,
  onComplete,
}: {
  items: Item[];
  onComplete: (events: Event[]) => void;
}) {
  const [sel, setSel] = useState<Set<number>>(new Set());

  function toggle(id: number) {
    const s = new Set(sel);
    s.has(id) ? s.delete(id) : s.add(id);
    setSel(s);
  }
  function submit() {
    onComplete([{ type: "grid", selected: [...sel], shown: items.map((i) => i.id) }]);
    setSel(new Set());
  }

  return (
    <div className="flex flex-col items-center gap-8">
      <div className="text-center">
        <div className="eyebrow mb-2">Curate a first impression</div>
        <h2 className="font-display font-light text-3xl text-ink">Choose everything you're drawn to</h2>
      </div>

      <div className="grid grid-cols-3 gap-4 max-w-[600px]">
        {items.map((it, idx) => {
          const on = sel.has(it.id);
          return (
            <motion.button key={it.id} onClick={() => toggle(it.id)}
              initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.03, duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
              whileHover={{ y: -4 }}
              className={`group relative aspect-[4/5] rounded-xl2 overflow-hidden frame transition
                ${on ? "shadow-lift ring-1 ring-ink" : "shadow-soft"}`}>
              <img src={it.image}
                className={`h-full w-full object-cover transition duration-500 ${on ? "scale-[1.02]" : "group-hover:scale-[1.03]"}`} />
              <div className={`absolute inset-0 transition ${on ? "bg-ink/10" : "bg-transparent"}`} />
              <div className="absolute bottom-0 inset-x-0 p-3 bg-gradient-to-t from-ink/55 to-transparent
                opacity-0 group-hover:opacity-100 transition">
                <div className="eyebrow text-paper/80 capitalize">{it.style || it.type}</div>
              </div>
              <div className={`absolute top-2.5 right-2.5 h-7 w-7 rounded-full grid place-items-center transition
                ${on ? "bg-ink text-paper" : "bg-paper/70 text-transparent border border-paper/60"}`}>
                <Check size={16} />
              </div>
            </motion.button>
          );
        })}
      </div>

      <button onClick={submit}
        className="btn-ink rounded-full pl-6 pr-5 h-11 text-sm flex items-center gap-2">
        Continue {sel.size > 0 && <span className="tabular-nums opacity-70">· {sel.size}</span>}
        <ArrowRight size={16} />
      </button>
    </div>
  );
}
