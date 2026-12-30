import { useState } from "react";
import { motion, useMotionValue, useTransform, AnimatePresence } from "framer-motion";
import type { Item, Event } from "../api";

export default function SwipeDeck({
  items,
  onComplete,
}: {
  items: Item[];
  onComplete: (events: Event[]) => void;
}) {
  const [i, setI] = useState(0);
  const [events, setEvents] = useState<Event[]>([]);
  const x = useMotionValue(0);
  const rotate = useTransform(x, [-250, 250], [-14, 14]);
  const likeOpacity = useTransform(x, [20, 140], [0, 1]);
  const nopeOpacity = useTransform(x, [-140, -20], [1, 0]);

  const top = items[i];

  function decide(liked: boolean) {
    if (!top) return;
    const ev: Event = { type: liked ? "like" : "dislike", item: top.id };
    const next = [...events, ev];
    setEvents(next);
    x.set(0);
    if (i + 1 >= items.length) onComplete(next);
    else setI(i + 1);
  }

  return (
    <div className="flex flex-col items-center gap-6">
      <div className="relative h-[420px] w-[320px]">
        <AnimatePresence>
          {items.slice(i, i + 3).reverse().map((it, idx, arr) => {
            const isTop = idx === arr.length - 1;
            return (
              <motion.div
                key={it.id}
                className="absolute inset-0 rounded-2xl overflow-hidden bg-white card-shadow no-select"
                style={isTop ? { x, rotate } : {}}
                initial={{ scale: 0.92, y: 18, opacity: 0 }}
                animate={{
                  scale: 1 - (arr.length - 1 - idx) * 0.04,
                  y: (arr.length - 1 - idx) * 10,
                  opacity: 1,
                }}
                exit={{ x: x.get() > 0 ? 400 : -400, opacity: 0, transition: { duration: 0.25 } }}
                drag={isTop ? "x" : false}
                dragConstraints={{ left: 0, right: 0 }}
                onDragEnd={(_, info) => {
                  if (info.offset.x > 120) decide(true);
                  else if (info.offset.x < -120) decide(false);
                }}
              >
                <img src={it.image} alt={it.type} className="h-full w-full object-cover pointer-events-none" />
                <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/70 to-transparent p-4 text-white">
                  <div className="text-sm capitalize opacity-90">{it.material} · {it.color}</div>
                  <div className="text-lg font-serif capitalize">{it.style || it.type}</div>
                </div>
                {isTop && (
                  <>
                    <motion.div style={{ opacity: likeOpacity }}
                      className="absolute top-6 left-6 border-2 border-sage text-sage font-bold px-3 py-1 rounded rotate-[-12deg]">
                      LOVE
                    </motion.div>
                    <motion.div style={{ opacity: nopeOpacity }}
                      className="absolute top-6 right-6 border-2 border-clay text-clay font-bold px-3 py-1 rounded rotate-[12deg]">
                      PASS
                    </motion.div>
                  </>
                )}
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
      <div className="flex gap-5">
        <button onClick={() => decide(false)}
          className="h-14 w-14 rounded-full bg-white card-shadow text-clay text-2xl hover:scale-110 transition">✕</button>
        <button onClick={() => decide(true)}
          className="h-14 w-14 rounded-full bg-white card-shadow text-sage text-2xl hover:scale-110 transition">♥</button>
      </div>
      <div className="text-xs text-ink/50">Drag or tap · {i + 1} / {items.length}</div>
    </div>
  );
}
