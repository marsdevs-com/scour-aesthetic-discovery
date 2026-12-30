import { useMemo } from "react";
import type { TasteMap as TM, Facet } from "../api";

// The designer's taste, mapped. Faint marks = the catalog's aesthetic space;
// filled = kept, ringed = passed; labelled circles = discovered facets.
export default function TasteMap({ map, facets }: { map: TM; facets: Facet[] }) {
  const W = 420, H = 300, pad = 22;

  const { sx, sy } = useMemo(() => {
    const pts = [
      ...map.background, ...map.liked.map((d) => d.xy),
      ...map.disliked.map((d) => d.xy), ...facets.map((f) => f.umap),
    ];
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const xmin = Math.min(...xs), xmax = Math.max(...xs);
    const ymin = Math.min(...ys), ymax = Math.max(...ys);
    return {
      sx: (x: number) => pad + ((x - xmin) / (xmax - xmin || 1)) * (W - 2 * pad),
      sy: (y: number) => pad + ((y - ymin) / (ymax - ymin || 1)) * (H - 2 * pad),
    };
  }, [map, facets]);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full">
      {map.background.map((p, i) => (
        <circle key={`b${i}`} cx={sx(p[0])} cy={sy(p[1])} r={1.5} fill="#1B1A17" opacity={0.07} />
      ))}
      {map.disliked.map((d, i) => (
        <circle key={`d${i}`} cx={sx(d.xy[0])} cy={sy(d.xy[1])} r={3} fill="none" stroke="#B4542E" strokeWidth={1.2} opacity={0.75} />
      ))}
      {map.liked.map((d, i) => (
        <circle key={`l${i}`} cx={sx(d.xy[0])} cy={sy(d.xy[1])} r={3.4} fill="#1B1A17" />
      ))}
      {facets.map((f, i) => {
        const r = 14 + f.weight * 26;
        return (
          <g key={`f${i}`}>
            <circle cx={sx(f.umap[0])} cy={sy(f.umap[1])} r={r} fill="#1B1A17" opacity={0.03} />
            <circle cx={sx(f.umap[0])} cy={sy(f.umap[1])} r={r} fill="none" stroke="#1B1A17" strokeWidth={1} strokeDasharray="2 3" opacity={0.5} />
            <text x={sx(f.umap[0])} y={sy(f.umap[1]) - r - 7} textAnchor="middle"
              fontFamily="'Playfair Display', serif" fontSize="13" fontStyle="italic" fill="#1A1714">
              {f.labels[0]?.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
