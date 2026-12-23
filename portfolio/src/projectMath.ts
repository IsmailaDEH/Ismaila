// Wigner density at x = 0 for an even cat, real alpha, [x,p] = i.
export function wignerCut(alpha: number, p: number) {
  const d = Math.SQRT2 * alpha
  const overlap = Math.exp(-d * d)
  return (Math.exp(-p * p) * (overlap + Math.cos(2 * d * p))) / (Math.PI * (1 + overlap))
}
export function sidebandRatio(n: number) {
  return n / (1 + n)
}
