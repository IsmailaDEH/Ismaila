import { describe, expect, it } from "vitest";
import { decodeWarnings, figureDirective, parseFigures, parseOpts, splitFigureMarkers, tableDirective } from "./directives";

describe("directives de rapport", () => {
  it("analyse les options principales et secondaires", () => {
    expect(parseOpts("run=12:plot=energy|caption=Énergie par spin|label=fig-e")).toEqual({
      main: { run: "12", plot: "energy" },
      extra: { caption: "Énergie par spin", label: "fig-e" },
    });
  });

  it("numérote les figures dans l'ordre et ignore les autres directives", () => {
    const md = "a {{scalars:run=1}}\n{{figure:run=3:plot=m|caption=M}}\n{{table:run=3}}\n{{figure:exec=abc.png}}\n{{ref:fig-x}}";
    const f = parseFigures(md);
    expect(f.map((x) => x.n)).toEqual([1, 2]);
    expect(f[0]).toMatchObject({ run: 3, plot: "m", caption: "M" });
    expect(f[1]).toMatchObject({ exec: "abc.png", run: undefined });
  });

  it("découpe le markdown résolu autour des marqueurs de figure", () => {
    const parts = splitFigureMarkers("intro\n[[Figure 1]]\nmilieu [[Figure 2]] fin");
    expect(parts.map((p) => p.kind)).toEqual(["md", "figure", "md", "figure", "md"]);
    expect(parts[3]).toEqual({ kind: "figure", n: 2 });
  });

  it("construit des directives sûres (pas de séparateurs dans la légende)", () => {
    expect(figureDirective({ run: 4, plot: "energy", caption: "a|b:c", label: "fig e!" })).toBe("{{figure:run=4:plot=energy|caption=a b c|label=fige}}");
    expect(figureDirective({ exec: "f.png" })).toBe("{{figure:exec=f.png}}");
    expect(tableDirective({ run: 2, table: "levels" })).toBe("{{table:run=2:table=levels}}");
    // aller-retour : la directive construite est relue à l'identique
    expect(parseFigures(figureDirective({ run: 9, plot: "p", caption: "Cap", label: "l" }))[0]).toMatchObject({ run: 9, plot: "p", caption: "Cap", label: "l" });
  });

  it("décode les avertissements échappés du serveur", () => {
    expect(decodeWarnings("PDF produit via Chromium : aucun moteur LaTeX d\\xe9tect\\xe9. | autre")).toEqual([
      "PDF produit via Chromium : aucun moteur LaTeX détecté.",
      "autre",
    ]);
    expect(decodeWarnings(null)).toEqual([]);
  });
});
