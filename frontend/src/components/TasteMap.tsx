import { useMemo } from "react";
import type { TasteMap as TM, Facet } from "../api";

// Project UMAP coords into an SVG viewbox. Background = catalog sample (where
// the whole aesthetic space lives); green = liked, clay = disliked; rings =
// discovered facets. This is the designer's "taste map".
export default function TasteMap({ map, facets }: { map: TM; facets: Facet[] }) {
  const W = 360, H = 260, pad = 14;

  const { sx, sy } = useMemo(() => {
    const pts = [
      ...map.background,
      ...map.liked.map((d) => d.xy),
      ...map.disliked.map((d) => d.xy),
      ...facets.map((f) => f.umap),
    ];
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const xmin = Math.min(...xs), xmax = Math.max(...xs);
    const ymin = Math.min(...ys), ymax = Math.max(...ys);
    const sx = (x: number) => pad + ((x - xmin) / (xmax - xmin || 1)) * (W - 2 * pad);
    const sy = (y: number) => pad + ((y - ymin) / (ymax - ymin || 1)) * (H - 2 * pad);
    return { sx, sy };
  }, [map, facets]);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full rounded-xl bg-sand/40">
      {map.background.map((p, i) => (
        <circle key={`b${i}`} cx={sx(p[0])} cy={sy(p[1])} r={1.6} fill="#1a1a1a" opacity={0.12} />
      ))}
      {map.disliked.map((d, i) => (
        <circle key={`d${i}`} cx={sx(d.xy[0])} cy={sy(d.xy[1])} r={3} fill="#b06a4f" opacity={0.7} />
      ))}
      {map.liked.map((d, i) => (
        <circle key={`l${i}`} cx={sx(d.xy[0])} cy={sy(d.xy[1])} r={3.5} fill="#6f7d6a" />
      ))}
      {facets.map((f, i) => (
        <g key={`f${i}`}>
          <circle cx={sx(f.umap[0])} cy={sy(f.umap[1])} r={10 + f.weight * 22}
            fill="none" stroke="#6f7d6a" strokeWidth={1.5} opacity={0.8} />
          <text x={sx(f.umap[0])} y={sy(f.umap[1]) - 14 - f.weight * 22} textAnchor="middle"
            className="fill-ink" fontSize="9" fontWeight="600">
            {f.labels[0]?.label}
          </text>
        </g>
      ))}
    </svg>
  );
}
