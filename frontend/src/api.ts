export type Item = {
  id: number;
  image: string;
  type: string;
  style: string;
  color: string;
  material: string;
  details: string;
  room_type: string;
  score?: number;
};

export type Batch = { mode: "swipe" | "pair" | "grid"; items: Item[] };

export type Stats = {
  engine: string;
  stage: string;
  n_signals: number;
  n_liked: number;
  n_disliked: number;
  turn: number;
  batch: Batch;
  session_id?: string;
};

export type Label = { label: string; score: number };
export type Count = { name: string; count: number };
export type Facet = {
  id: number;
  weight: number;
  labels: Label[];
  materials: Count[];
  colors: Count[];
  types: Count[];
  umap: [number, number];
  exemplars: Item[];
};
export type TasteMap = {
  background: [number, number][];
  liked: { id: number; xy: [number, number] }[];
  disliked: { id: number; xy: [number, number] }[];
};
export type Profile = {
  n_signals: number;
  n_liked: number;
  n_disliked: number;
  stage: string;
  engine: string;
  summary_labels: Label[];
  materials: Count[];
  colors: Count[];
  types: Count[];
  facets: Facet[];
  map: TasteMap;
};

export type Event =
  | { type: "like"; item: number }
  | { type: "dislike"; item: number }
  | { type: "choice"; winner: number; loser: number }
  | { type: "grid"; selected: number[]; shown: number[] };

const J = { "Content-Type": "application/json" };

export async function getConfig() {
  return (await fetch("/api/config")).json();
}

export async function createSession(engine: string, mode: string, k: number): Promise<Stats> {
  const r = await fetch("/api/session", {
    method: "POST",
    headers: J,
    body: JSON.stringify({ engine, mode, k }),
  });
  return r.json();
}

export async function sendFeedback(
  sid: string,
  events: Event[],
  mode: string,
  k: number
): Promise<Stats> {
  const r = await fetch(`/api/session/${sid}/feedback`, {
    method: "POST",
    headers: J,
    body: JSON.stringify({ events, mode, k }),
  });
  return r.json();
}

export async function nextBatch(sid: string, mode: string, k: number): Promise<Stats> {
  const r = await fetch(`/api/session/${sid}/next?mode=${mode}&k=${k}`);
  return r.json();
}

export async function getProfile(sid: string): Promise<Profile> {
  return (await fetch(`/api/session/${sid}/profile`)).json();
}

export async function getRecs(sid: string, k = 12): Promise<{ items: Item[] }> {
  return (await fetch(`/api/session/${sid}/recommendations?k=${k}`)).json();
}

export async function switchEngine(sid: string, engine: string): Promise<Stats> {
  const r = await fetch(`/api/session/${sid}/engine`, {
    method: "POST",
    headers: J,
    body: JSON.stringify({ engine }),
  });
  return r.json();
}

export async function editProfile(sid: string, weights: number[]): Promise<{ items: Item[] }> {
  const r = await fetch(`/api/session/${sid}/profile/edit`, {
    method: "POST",
    headers: J,
    body: JSON.stringify({ weights }),
  });
  return r.json();
}
