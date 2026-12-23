import { it, expect } from 'vitest'
import { wignerCut, sidebandRatio } from '../src/projectMath'
it('even cat has even parity at the origin and approaches vacuum at α = 0', () => {
  expect(wignerCut(2, 0)).toBeCloseTo(1 / Math.PI)
  expect(wignerCut(0, 1)).toBeCloseTo(Math.exp(-1) / Math.PI)
  expect(wignerCut(2, 0.52)).toBeLessThan(0)
})
it('the red thermal sideband vanishes in the ground state', () => {
  expect(sidebandRatio(0)).toBe(0)
  expect(sidebandRatio(1)).toBe(0.5)
})
