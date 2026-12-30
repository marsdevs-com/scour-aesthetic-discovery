import { useEffect, useRef, useState } from "react";
import { motion, useMotionValue, useTransform, animate } from "framer-motion";
import type { Item, Event } from "../api";
import { Pass, Keep } from "../icons";

// Each card owns its OWN motion value and animates itself off-screen imperatively
// before unmounting — a single shared motion value bound into `style` conflicts
// with exit animations and freezes the card mid-swipe.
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
    const next: Event[] = [...events, { type: liked ? "like" : "dislike", item: id }];
    if (i + 1 >= items.length) onComplete(next);
    else { setEvents(next); setI(i + 1); }
  }

  const stack = items.slice(i, i + 3);

  return (
    <div className="flex flex-col items-center gap-8">
      <div className="relative h-[460px] w-[340px]">
        {stack.map((it, idx) => ({ it, depth: idx })).reverse().map(({ it, depth }) => (
          <SwipeCard key={it.id} item={it} depth={depth} front={depth === 0}
            onVote={onVote} voteRef={depth === 0 ? voteRef : undefined} />
        ))}
      </div>

      <div className="flex items-center gap-10">
        <CircleBtn label="Pass" onClick={() => voteRef.current?.(false)} tone="ink">
          <Pass size={20} />
        </CircleBtn>
        <span className="eyebrow tabular-nums">{Math.min(i + 1, items.length)} / {items.length}</span>
        <CircleBtn label="Keep" onClick={() => voteRef.current?.(true)} tone="sage">
          <Keep size={18} />
        </CircleBtn>
      </div>
      <div className="eyebrow text-mute">Drag left to pass · right to keep</div>
    </div>
  );
}

function CircleBtn({ children, label, onClick, tone }: {
  children: React.ReactNode; label: string; onClick: () => void; tone: "ink" | "sage";
}) {
  return (
    <button onClick={onClick} aria-label={label}
      className={`group h-16 w-16 rounded-full border border-line bg-canvas grid place-items-center
        shadow-soft transition hover:-translate-y-0.5 ${tone === "sage" ? "hover:text-sage" : "hover:text-ink"} text-graphite`}>
      {children}
    </button>
  );
}

function SwipeCard({ item, depth, front, onVote, voteRef }: {
  item: Item; depth: number; front: boolean;
  onVote: (id: number, liked: boolean) => void;
  voteRef?: React.MutableRefObject<((liked: boolean) => void) | null>;
}) {
  const x = useMotionValue(0);
  const rotate = useTransform(x, [-260, 260], [-11, 11]);
  const keepOpacity = useTransform(x, [30, 150], [0, 1]);
  const passOpacity = useTransform(x, [-150, -30], [1, 0]);
  const leaving = useRef(false);

  async function vote(liked: boolean) {
    if (leaving.current) return;
    leaving.current = true;
    await animate(x, liked ? 600 : -600, { duration: 0.3, ease: "easeIn" });
    onVote(item.id, liked);
  }
  useEffect(() => { if (voteRef) voteRef.current = vote; }, [voteRef]);

  return (
    <motion.div
      className="absolute inset-0 rounded-xl2 overflow-hidden bg-canvas border border-line shadow-soft no-select"
      style={front ? { x, rotate, zIndex: 10 } : { zIndex: 0 }}
      initial={{ scale: 0.94, y: 16, opacity: 0 }}
      animate={{ scale: 1 - depth * 0.035, y: depth * 12, opacity: 1 }}
      transition={{ type: "spring", stiffness: 300, damping: 30 }}
      drag={front ? "x" : false}
      dragSnapToOrigin
      onDragEnd={front ? (_, info) => {
        if (info.offset.x > 110 || info.velocity.x > 650) vote(true);
        else if (info.offset.x < -110 || info.velocity.x < -650) vote(false);
      } : undefined}
    >
      <img src={item.image} alt={item.type} className="h-full w-full object-cover pointer-events-none" />
      <div className="absolute inset-0 bg-gradient-to-t from-ink/55 via-transparent to-transparent" />
      <div className="absolute bottom-0 inset-x-0 p-5 text-paper">
        <div className="eyebrow text-paper/70">{item.material} · {item.color}</div>
        <div className="font-display text-2xl capitalize mt-1 leading-tight">{item.style || item.type}</div>
      </div>
      {front && (
        <>
          <motion.div style={{ opacity: keepOpacity }}
            className="absolute top-6 left-6 eyebrow text-paper bg-sage/90 px-3 py-1.5 rounded-full">Keep</motion.div>
          <motion.div style={{ opacity: passOpacity }}
            className="absolute top-6 right-6 eyebrow text-paper bg-ink/80 px-3 py-1.5 rounded-full">Pass</motion.div>
        </>
      )}
    </motion.div>
  );
}
