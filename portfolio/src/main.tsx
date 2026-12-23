import { Lab } from './Lab'
import { Research, Profile, Contact } from './profile'
import { Projects } from './projects'
import { StrictMode, useState, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/dm-sans'
import '@fontsource/newsreader/latin-400.css'
import '@fontsource/ibm-plex-mono/latin-500.css'
import './styles.css'
import { Header, Hero } from './ui'
import { languageFromSearch, type Language } from './locales'

function App() {
  const [lang, setLang] = useState(() => languageFromSearch(location.search))
  const [project, setProject] = useState('cat')
  const fr = lang === 'fr'
  useEffect(() => {
    document.documentElement.lang = lang
    document.title = fr
      ? 'Ismaila Amadou DEH | Physique fondamentale et théories quantiques'
      : 'Ismaila Amadou DEH | Fundamental Physics & Quantum Theories'
  }, [lang, fr])
  function switchLang(to: Language) {
    const url = new URL(location.href)
    if (to === 'fr') url.searchParams.set('lang', to)
    else url.searchParams.delete('lang')
    history.replaceState(null, '', url)
    setLang(to)
  }
  return (
    <>
      <Header lang={lang} switchLang={switchLang} />
      <main id="content">
        <Hero fr={fr} openCat={() => setProject('cat')} />
        <Research fr={fr} />
        <Projects fr={fr} active={project} set={setProject} />
        <Profile fr={fr} />
        <Lab fr={fr} />
      </main>
      <Contact fr={fr} />
    </>
  )
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
