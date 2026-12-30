import { useEffect, useRef, useState } from "react";
import { motion, useMotionValue, useTransform, animate } from "framer-motion";
import type { Item, Event } from "../api";

// Each card owns its OWN motion value and animates itself off-screen imperatively
// before unmounting. (A single shared motion value bound into `style` conflicts
// with AnimatePresence exits — the controlled value wins and the card freezes
// mid-exit, which blocked reject/like. This design avoids that entirely.)
export default function SwipeDeck({
  items,
  onComplete,
}: {
  items: Item[];
  onComplete: (events: Event[]) => void;
}) {
  const [i, setI] = useState(0);
  const [events, setEvents] = useState<Event[]>([]);
  const voteRef = useRef<((liked: boolean) => void) | null>(null);

  function onVote(id: number, liked: boolean) {
    const ev: Event = { type: liked ? "like" : "dislike", item: id };
    const next = [...events, ev];
    if (i + 1 >= items.length) onComplete(next);
    else {
      setEvents(next);
      setI(i + 1);
    }
  }

  const stack = items.slice(i, i + 3);

  return (
    <div className="flex flex-col items-center gap-6">
      <div className="relative h-[420px] w-[320px]">
        {stack
          .map((it, idx) => ({ it, depth: idx })) // depth 0 = front
          .reverse() // render back-to-front so the front card is last (on top)
          .map(({ it, depth }) => (
            <SwipeCard
              key={it.id}
              item={it}
              depth={depth}
              front={depth === 0}
              onVote={onVote}
              voteRef={depth === 0 ? voteRef : undefined}
            />
          ))}
      </div>
      <div className="flex gap-5">
        <button
          onClick={() => voteRef.current?.(false)}
          className="h-14 w-14 rounded-full bg-white card-shadow text-clay text-2xl hover:scale-110 transition"
        >
          ✕
        </button>
        <button
          onClick={() => voteRef.current?.(true)}
          className="h-14 w-14 rounded-full bg-white card-shadow text-sage text-2xl hover:scale-110 transition"
        >
          ♥
        </button>
      </div>
      <div className="text-xs text-ink/50">Drag or tap · {Math.min(i + 1, items.length)} / {items.length}</div>
    </div>
  );
}

function SwipeCard({
  item,
  depth,
  front,
  onVote,
  voteRef,
}: {
  item: Item;
  depth: number;
  front: boolean;
  onVote: (id: number, liked: boolean) => void;
  voteRef?: React.MutableRefObject<((liked: boolean) => void) | null>;
}) {
  const x = useMotionValue(0);
  const rotate = useTransform(x, [-250, 250], [-14, 14]);
  const likeOpacity = useTransform(x, [20, 140], [0, 1]);
  const nopeOpacity = useTransform(x, [-140, -20], [1, 0]);
  const leaving = useRef(false);

  async function vote(liked: boolean) {
    if (leaving.current) return;
    leaving.current = true;
    await animate(x, liked ? 560 : -560, { duration: 0.28, ease: "easeIn" });
    onVote(item.id, liked);
  }

  // Register this card's vote() so the ✕ / ♥ buttons drive the front card.
  useEffect(() => {
    if (voteRef) voteRef.current = vote;
  }, [voteRef]);

  return (
    <motion.div
      className="absolute inset-0 rounded-2xl overflow-hidden bg-white card-shadow no-select"
      style={front ? { x, rotate, zIndex: 10 } : { zIndex: 0 }}
      initial={{ scale: 0.92, y: 18, opacity: 0 }}
      animate={{ scale: 1 - depth * 0.04, y: depth * 10, opacity: 1 }}
      transition={{ type: "spring", stiffness: 300, damping: 30 }}
      drag={front ? "x" : false}
      dragSnapToOrigin
      onDragEnd={
        front
          ? (_, info) => {
              if (info.offset.x > 100 || info.velocity.x > 600) vote(true);
              else if (info.offset.x < -100 || info.velocity.x < -600) vote(false);
            }
          : undefined
      }
    >
      <img src={item.image} alt={item.type} className="h-full w-full object-cover pointer-events-none" />
      <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/70 to-transparent p-4 text-white">
        <div className="text-sm capitalize opacity-90">{item.material} · {item.color}</div>
        <div className="text-lg font-serif capitalize">{item.style || item.type}</div>
      </div>
      {front && (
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
}
