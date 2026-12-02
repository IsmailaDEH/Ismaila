/** Schéma SVG d'un circuit quantique (portes à un qubit, contrôlées, SWAP, mesure). */
interface Gate {
  name: string;
  targets: number[];
  controls: number[];
  params?: number[];
}

export function CircuitDiagram({ n, gates }: { n: number; gates: Gate[] }) {
  // Placement en colonnes : une porte occupe une colonne si elle chevauche les fils d'une autre
  const cols: Gate[][] = [];
  const lastCol = new Array(n).fill(-1);
  for (const g of gates) {
    const wires = [...g.targets, ...(g.controls || [])];
    const lo = Math.min(...wires);
    const hi = Math.max(...wires);
    let c = 0;
    for (let w = lo; w <= hi; w++) c = Math.max(c, lastCol[w] + 1);
    (cols[c] ||= []).push(g);
    for (let w = lo; w <= hi; w++) lastCol[w] = c;
  }
  const dx = 58;
  const dy = 44;
  const x0 = 56;
  const W = x0 + Math.max(cols.length, 1) * dx + 30;
  const H = n * dy + 16;
  const y = (q: number) => 24 + q * dy;
  const x = (c: number) => x0 + c * dx + dx / 2;
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-sunken p-2" data-testid="circuit">
      <svg width={W} height={H} role="img" aria-label="quantum circuit" className="font-mono">
        {Array.from({ length: n }, (_, q) => (
          <g key={q}>
            <text x={8} y={y(q) + 4} fontSize={12} fill="var(--text-muted)">
              q{q}
            </text>
            <line x1={36} x2={W - 10} y1={y(q)} y2={y(q)} stroke="var(--border-strong)" strokeWidth={1.5} />
          </g>
        ))}
        {cols.map((col, c) =>
          col.map((g, k) => {
            const X = x(c);
            const name = g.name.toUpperCase();
            const ctrl = g.controls || [];
            const all = [...g.targets, ...ctrl];
            const lo = Math.min(...all);
            const hi = Math.max(...all);
            const label = g.params?.length ? `${name}(${g.params.map((p) => (+p).toFixed(2)).join(",")})` : name;
            const elems = [];
            if (hi > lo) elems.push(<line key="v" x1={X} x2={X} y1={y(lo)} y2={y(hi)} stroke="var(--accent-2)" strokeWidth={1.6} />);
            for (const q of ctrl) elems.push(<circle key={`c${q}`} cx={X} cy={y(q)} r={5} fill="var(--accent-2)" />);
            if (name === "SWAP") {
              for (const q of g.targets)
                elems.push(
                  <g key={`s${q}`} stroke="var(--accent-2)" strokeWidth={2}>
                    <line x1={X - 6} x2={X + 6} y1={y(q) - 6} y2={y(q) + 6} />
                    <line x1={X - 6} x2={X + 6} y1={y(q) + 6} y2={y(q) - 6} />
                  </g>,
                );
            } else if ((name === "CNOT" || name === "CX") && ctrl.length) {
              for (const q of g.targets)
                elems.push(
                  <g key={`t${q}`}>
                    <circle cx={X} cy={y(q)} r={10} fill="var(--panel)" stroke="var(--accent-2)" strokeWidth={1.8} />
                    <line x1={X - 10} x2={X + 10} y1={y(q)} y2={y(q)} stroke="var(--accent-2)" strokeWidth={1.8} />
                    <line x1={X} x2={X} y1={y(q) - 10} y2={y(q) + 10} stroke="var(--accent-2)" strokeWidth={1.8} />
                  </g>,
                );
            } else if (name === "CZ" && ctrl.length) {
              for (const q of g.targets) elems.push(<circle key={`z${q}`} cx={X} cy={y(q)} r={5} fill="var(--accent-2)" />);
            } else {
              const bw = Math.max(30, label.length * 7 + 10);
              for (const q of g.targets)
                elems.push(
                  <g key={`b${q}`}>
                    <rect x={X - bw / 2} y={y(q) - 14} width={bw} height={28} rx={6} fill="var(--panel)" stroke={name === "MEASURE" || name === "M" ? "var(--warn)" : "var(--accent)"} strokeWidth={1.6} />
                    <text x={X} y={y(q) + 4} fontSize={label.length > 6 ? 9 : 11} textAnchor="middle" fill="var(--text)">
                      {name === "MEASURE" ? "M" : label}
                    </text>
                  </g>,
                );
            }
            return <g key={`${c}-${k}`}>{elems}</g>;
          }),
        )}
      </svg>
    </div>
  );
}
