export const radians = (deg: number) => (Math.PI * deg) / 180
export const singlet = (a: number, b: number) => -Math.cos(radians(a - b))
export function chsh(a: number, ap: number, b: number, bp: number) {
  return singlet(a, b) - singlet(a, bp) + singlet(ap, b) + singlet(ap, bp)
}
export function qubit(theta: number, phi: number) {
  const t = radians(theta),
    p = radians(phi)
  return {
    x: Math.sin(t) * Math.cos(p),
    y: Math.sin(t) * Math.sin(p),
    z: Math.cos(t),
    p0: Math.cos(t / 2) ** 2,
    p1: Math.sin(t / 2) ** 2,
  }
}
// A minimum-uncertainty packet, m = ℏ = 1, initial centre zero.
export function packet(t: number, k: number, width = 1) {
  const centre = k * t,
    sigma = Math.hypot(width, t / (2 * width))
  return {
    centre,
    sigma,
    density: (x: number) =>
      Math.exp(-0.5 * ((x - centre) / sigma) ** 2) / (sigma * Math.sqrt(2 * Math.PI)),
  }
}
export function slits(sinTheta: number, wavelength: number, width: number, spacing: number) {
  const u = (Math.PI * sinTheta) / wavelength
  const v = width * u
  const envelope = v === 0 ? 1 : (Math.sin(v) / v) ** 2
  return { envelope, intensity: envelope * Math.cos(spacing * u) ** 2 }
}

export type Lattice = { side: number; spins: Int8Array; seed: number; sweeps: number }
// A reproducible pseudo-random sequence keeps React state transitions pure.
function uniform(state: Lattice) {
  let x = state.seed
  x ^= x << 13
  x ^= x >>> 17
  x ^= x << 5
  state.seed = x >>> 0
  return state.seed / 4294967296
}
export function lattice(side = 48, seed = 421) {
  const state = { side, spins: new Int8Array(side * side), seed, sweeps: 0 }
  for (let i = 0; i < state.spins.length; i++) state.spins[i] = uniform(state) < 0.5 ? -1 : 1
  return state
}
function right(i: number, n: number) {
  return (i + 1) % n ? i + 1 : i + 1 - n
}
function left(i: number, n: number) {
  return i % n ? i - 1 : i + n - 1
}
export function observables({ spins: s, side: n }: Lattice) {
  let energy = 0,
    magnetisation = 0
  for (let i = 0; i < s.length; i++) {
    // Each periodic bond contributes once, in units of J.
    energy -= s[i] * (s[right(i, n)] + s[(i + n) % s.length])
    magnetisation += s[i]
  }
  return { energy: energy / s.length, magnetisation: magnetisation / s.length }
}
export function deltaEnergy({ spins: s, side: n }: Lattice, i: number) {
  return (
    2 *
    s[i] *
    (s[right(i, n)] + s[left(i, n)] + s[(i + n) % s.length] + s[(i + s.length - n) % s.length])
  )
}
export function sweep(prev: Lattice, temp: number) {
  const state = { ...prev, spins: prev.spins.slice(), sweeps: prev.sweeps + 1 }
  for (let k = 0; k < state.spins.length; k++) {
    const i = Math.floor(uniform(state) * state.spins.length)
    const delta = deltaEnergy(state, i)
    if (delta <= 0 || uniform(state) < Math.exp(-delta / temp)) state.spins[i] *= -1
  }
  return state
}
