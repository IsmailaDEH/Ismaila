export type Language = 'en' | 'fr'
export const languageFromSearch = (search: string): Language =>
  new URLSearchParams(search).get('lang') === 'fr' ? 'fr' : 'en'
export const sections = {
  about: ['About', 'À propos'],
  education: ['Education', 'Parcours'],
  research: ['Research', 'Recherche'],
  projects: ['Projects', 'Projets'],
  skills: ['Skills', 'Compétences'],
  lab: ['Quantum Lab', 'Quantum Lab'],
  contact: ['Contact', 'Contact'],
}
export const github = 'https://github.com/IsmailaDEH'
export const linkedin = 'https://www.linkedin.com/in/ismaila-amadou-deh'
