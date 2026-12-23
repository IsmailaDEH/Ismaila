import { expect, it } from 'vitest'
import { languageFromSearch, sections } from '../src/locales'
it('defaults to English and supports a link to the French version', () => {
  expect(languageFromSearch('')).toBe('en')
  expect(languageFromSearch('?lang=fr')).toBe('fr')
  expect(languageFromSearch('?lang=other')).toBe('en')
})
it('names each destination in both languages', () => {
  for (const names of Object.values(sections)) expect(names.filter(Boolean)).toHaveLength(2)
})
