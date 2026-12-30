import { useState } from "react";
import { motion } from "framer-motion";
import type { Item, Event } from "../api";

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
    onComplete([
      { type: "grid", selected: [...sel], shown: items.map((i) => i.id) },
    ]);
    setSel(new Set());
  }

  return (
    <div className="flex flex-col items-center gap-5">
      <div className="text-ink/70 font-serif text-lg">Tap everything you're drawn to</div>
      <div className="grid grid-cols-3 gap-3 max-w-[560px]">
        {items.map((it) => {
          const on = sel.has(it.id);
          return (
            <motion.button
              key={it.id}
              whileTap={{ scale: 0.95 }}
              onClick={() => toggle(it.id)}
              className={`relative aspect-square rounded-xl overflow-hidden bg-white card-shadow transition ${
                on ? "ring-4 ring-sage" : "ring-0 opacity-90 hover:opacity-100"
              }`}
            >
              <img src={it.image} className="h-full w-full object-cover" />
              {on && (
                <div className="absolute top-2 right-2 h-6 w-6 rounded-full bg-sage text-white grid place-items-center text-sm">
                  ✓
                </div>
              )}
            </motion.button>
          );
        })}
      </div>
      <button
        onClick={submit}
        className="px-6 py-2 rounded-full bg-ink text-paper hover:bg-clay transition"
      >
        Continue {sel.size > 0 ? `(${sel.size})` : ""}
      </button>
    </div>
  );
}
