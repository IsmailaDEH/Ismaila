import { describe, expect, it } from "vitest";
import { animationRange, bounds3d, decodeSpins, flattenSpins, lerpStops, minMax, pushWindow } from "./helpers";
import { coerce, defaults, fromLogPos, isRelevant, sliderStep, toLogPos } from "../components/sim/paramUtils";
import type { ParamSpec } from "../lib/types";

const P = (o: Partial<ParamSpec>): ParamSpec => ({
  name: "x", label: { fr: "x", en: "x" }, default: 1, unit: "", kind: "float",
  min: 0, max: 10, step: null, choices: null, help: null, log: false, ...o,
});

describe("viz helpers", () => {
  it("decodes compact spin strings", () => {
    expect(Array.from(decodeSpins("1001"))).toEqual([1, -1, -1, 1]);
  });
  it("flattens spin rows", () => {
    const [d, w, h] = flattenSpins([[1, -1], [-1, -1], [1, 1]]);
    expect([w, h]).toEqual([2, 3]);
    expect(Array.from(d)).toEqual([1, -1, -1, -1, 1, 1]);
  });
  it("interpolates colour stops and clamps", () => {
    expect(lerpStops([[0, 0, 0], [1, 1, 1]], 0.5)).toEqual([0.5, 0.5, 0.5]);
    expect(lerpStops([[0, 0, 0], [1, 1, 1]], 3)).toEqual([1, 1, 1]);
  });
  it("min/max ignores nulls and handles constants", () => {
    expect(minMax([null, 2, -1, NaN])).toEqual([-1, 2]);
    expect(minMax([3, 3])).toEqual([2, 4]);
  });
  it("3D bounds", () => {
    const b = bounds3d([[0, 0, 0], [2, 0, 0]]);
    expect(b.center).toEqual([1, 0, 0]);
    expect(b.radius).toBeCloseTo(1);
  });
  it("animation range spans all frames with padding", () => {
    const [lo, hi] = animationRange([{ traces: [{ y: [0, 1] }] }, { traces: [{ y: [2] }] }]);
    expect(lo).toBeLessThan(0);
    expect(hi).toBeGreaterThan(2);
  });
  it("sliding window", () => {
    const a = [1, 2, 3];
    pushWindow(a, 4, 3);
    expect(a).toEqual([2, 3, 4]);
  });
});

describe("param utils", () => {
  it("defaults", () => expect(defaults([P({ name: "a", default: 3 })])).toEqual({ a: 3 }));
  it("coerces numbers with bounds", () => {
    expect(coerce(P({}), "2,5")).toEqual([2.5, null]);
    expect(coerce(P({}), "abc")[1]).not.toBeNull();
    expect(coerce(P({}), 11)[1]).toBe("≤ 10");
    expect(coerce(P({ kind: "int" }), 2.4)).toEqual([2, "entier attendu"]);
  });
  it("coerces choices and bools", () => {
    expect(coerce(P({ kind: "choice", choices: ["a", "b"], default: "a" }), "c")[1]).not.toBeNull();
    expect(coerce(P({ kind: "bool" }), "true")[0]).toBe(true);
  });
  it("log slider round-trips", () => {
    const p = P({ min: 1e-3, max: 10, log: true });
    expect(fromLogPos(p, toLogPos(p, 0.1))).toBeCloseTo(0.1, 3);
  });
  it("slider step", () => {
    expect(sliderStep(P({ min: 0, max: 10 }))).toBeCloseTo(0.1);
    expect(sliderStep(P({ kind: "int" }))).toBe(1);
  });
  it("hides scan-only params in single mode", () => {
    expect(isRelevant(P({ name: "T_min" }), { mode: "single" })).toBe(false);
    expect(isRelevant(P({ name: "T" }), { mode: "scan" })).toBe(false);
    expect(isRelevant(P({ name: "expr" }), { potential: "harmonic" })).toBe(false);
  });
});
