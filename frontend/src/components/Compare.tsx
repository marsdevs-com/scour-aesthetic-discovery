import { motion } from "framer-motion";
import type { Item, Event } from "../api";

export default function Compare({
  items,
  onComplete,
}: {
  items: Item[];
  onComplete: (events: Event[]) => void;
}) {
  if (items.length < 2) return null;
  const [a, b] = items;

  function pick(winner: Item, loser: Item) {
    onComplete([{ type: "choice", winner: winner.id, loser: loser.id }]);
  }

  return (
    <div className="flex flex-col items-center gap-5">
      <div className="text-ink/70 font-serif text-lg">Which speaks to you more?</div>
      <div className="flex gap-6">
        {[a, b].map((it, idx) => (
          <motion.button
            key={it.id}
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.98 }}
            initial={{ opacity: 0, x: idx === 0 ? -30 : 30 }}
            animate={{ opacity: 1, x: 0 }}
            onClick={() => pick(it, idx === 0 ? b : a)}
            className="relative w-[300px] h-[360px] rounded-2xl overflow-hidden bg-white card-shadow"
          >
            <img src={it.image} className="h-full w-full object-cover" />
            <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/70 to-transparent p-4 text-white text-left">
              <div className="text-sm capitalize opacity-90">{it.material} · {it.color}</div>
              <div className="text-lg font-serif capitalize">{it.style || it.type}</div>
            </div>
          </motion.button>
        ))}
      </div>
      <button onClick={() => onComplete([])} className="text-xs text-ink/40 underline">
        skip — show me another pair
      </button>
    </div>
  );
}
