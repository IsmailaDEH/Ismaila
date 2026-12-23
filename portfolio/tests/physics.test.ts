import { describe, expect, it } from 'vitest'
import {
  chsh,
  singlet,
  qubit,
  packet,
  slits,
  lattice,
  sweep,
  deltaEnergy,
  observables,
} from '../src/lab/physics'

describe('periodic ferromagnetic Ising lattice', () => {
  it('counts each bond once and charges 8J for an isolated flip', () => {
    const state = lattice(6)
    state.spins.fill(1)
    expect(observables(state)).toEqual({ energy: -2, magnetisation: 1 })
    expect(deltaEnergy(state, 0)).toEqual(8)
    expect(sweep(state, 0).spins).toEqual(state.spins)
  })
  it('agrees with recomputation at every site including the edges', () => {
    const state = lattice(5)
    const initial = observables(state).energy
    state.spins.forEach((_, i) => {
      const predicted = deltaEnergy(state, i)
      state.spins[i] *= -1
      expect((observables(state).energy - initial) * 25).toBeCloseTo(predicted)
      state.spins[i] *= -1
    })
  })
  it('uses deterministic single-site updates and preserves the input', () => {
    const state = lattice(),
      next = sweep(state, 2)
    expect(next).toEqual(sweep(lattice(), 2))
    expect(state).toEqual(lattice())
    expect(next.spins.every((s) => Math.abs(s) === 1)).toBe(true)
    expect(next.spins).not.toEqual(state.spins)
  })
})
describe('free Gaussian', () => {
  it('conserves probability while the centre and variance evolve', () => {
    const { centre, sigma, density } = packet(4, 1.5)
    expect(centre).toBe(6)
    expect(sigma ** 2).toBeCloseTo(5)
    let norm = 0,
      mean = 0,
      variance = 0
    for (let i = -4000; i <= 4000; i++) {
      const x = i * 0.01,
        p = density(x) * 0.01
      norm += p
      mean += x * p
      variance += p * (x - centre) ** 2
    }
    expect(norm).toBeCloseTo(1, 8)
    expect(mean).toBeCloseTo(centre, 8)
    expect(variance).toBeCloseTo(5, 8)
  })
})
describe('Fraunhofer interference', () => {
  it('has a bright centre, mirror symmetry and two kinds of zeros', () => {
    const I = (s: number) => slits(s, 0.5, 10, 40)
    expect(I(0).intensity).toBe(1)
    expect(I(0.012)).toEqual(I(-0.012))
    expect(I(0.5 / 80).intensity).toBeCloseTo(0, 12)
    expect(I(0.5 / 10).envelope).toBeCloseTo(0, 12)
  })
})
describe('Bloch sphere', () => {
  it('maps poles and equatorial states correctly', () => {
    expect(qubit(0, 0).p0).toBe(1)
    expect(qubit(180, 0).p1).toBe(1)
    expect(qubit(90, 90).y).toBeCloseTo(1)
    expect(qubit(90, 0).p0).toBeCloseTo(0.5)
  })
  it('preserves norm and total probability', () => {
    for (let t = 0; t <= 180; t += 4) {
      const { x, y, z, p0, p1 } = qubit(t, t * 2)
      expect(x * x + y * y + z * z).toBeCloseTo(1, 12)
      expect(p0 + p1).toBeCloseTo(1, 12)
    }
  })
})
describe('CHSH spin convention', () => {
  it('uses anti-correlation and reaches the Tsirelson bound', () => {
    expect(singlet(15, 15)).toBe(-1)
    expect(chsh(0, 90, 45, 135)).toBeCloseTo(-2 * Math.SQRT2, 12)
  })
  it('bounds local assignments and the quantum angle grid', () => {
    for (let i = 0; i < 16; i++) {
      const [a, ap, b, bp] = [1, 2, 4, 8].map((bit) => (i & bit ? 1 : -1))
      expect(Math.abs(a * b - a * bp + ap * b + ap * bp)).toBe(2)
    }
    let max = 0
    for (let ap = 0; ap <= 180; ap += 15)
      for (let b = 0; b <= 180; b += 15)
        for (let bp = 0; bp <= 180; bp += 15) max = Math.max(max, Math.abs(chsh(0, ap, b, bp)))
    expect(max).toBeCloseTo(2 * Math.SQRT2, 10)
  })
})
