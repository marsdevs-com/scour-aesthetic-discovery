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
  const pick = (w: Item, l: Item) => onComplete([{ type: "choice", winner: w.id, loser: l.id }]);

  return (
    <div className="flex flex-col items-center gap-9">
      <div className="text-center">
        <div className="eyebrow mb-2">A considered choice</div>
        <h2 className="font-display font-light text-3xl text-ink">Which one speaks to you?</h2>
      </div>
      <div className="flex items-stretch gap-6">
        <Choice item={a} onPick={() => pick(a, b)} side="left" />
        <div className="self-center font-display italic text-mute text-xl">or</div>
        <Choice item={b} onPick={() => pick(b, a)} side="right" />
      </div>
      <button onClick={() => onComplete([])} className="eyebrow text-mute hover:text-ink transition">
        Neither · show another pair
      </button>
    </div>
  );
}

function Choice({ item, onPick, side }: { item: Item; onPick: () => void; side: "left" | "right" }) {
  return (
    <motion.button
      initial={{ opacity: 0, x: side === "left" ? -24 : 24 }}
      animate={{ opacity: 1, x: 0 }}
      whileHover={{ y: -6 }}
      transition={{ duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
      onClick={onPick}
      className="group relative w-[320px] h-[400px] rounded-xl2 overflow-hidden frame shadow-soft text-left"
    >
      <img src={item.image} className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]" />
      <div className="absolute inset-0 bg-gradient-to-t from-ink/55 via-transparent to-transparent" />
      <div className="absolute bottom-0 inset-x-0 p-5 text-paper">
        <div className="eyebrow text-paper/70">{item.material} · {item.color}</div>
        <div className="font-display text-2xl capitalize mt-1 leading-tight">{item.style || item.type}</div>
      </div>
      <div className="absolute top-4 left-4 h-8 w-8 rounded-full border border-paper/50 grid place-items-center
        opacity-0 group-hover:opacity-100 transition text-paper text-sm">✓</div>
    </motion.button>
  );
}
