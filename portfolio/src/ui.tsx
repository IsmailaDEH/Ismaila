import { useEffect, useRef, useState } from 'react'
import { sections, type Language } from './locales'

export function Arrow({ up = false }: { up?: boolean }) {
  return (
    <svg
      aria-hidden="true"
      width="20"
      height="20"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
    >
      <path transform={up ? 'rotate(-45 10 10)' : undefined} d="M1 10h17m-6-6 6 6-6 6" />
    </svg>
  )
}
export function CV({ fr }: { fr: boolean }) {
  return (
    <a
      className="button cv"
      download={'Ismaila-Amadou-DEH-' + (fr ? 'FR' : 'EN') + '.pdf'}
      href={fr ? './cv-fr.pdf' : './cv-en.pdf'}
      aria-label={fr ? 'Télécharger le CV en français (PDF)' : 'Download English CV (PDF)'}
    >
      CV
      <svg
        aria-hidden="true"
        width="18"
        height="19"
        viewBox="0 0 18 19"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      >
        <path d="M9 1v12m-5-5 5 5 5-5M2 12v5h14v-5" />
      </svg>
    </a>
  )
}
export function Header({
  lang,
  switchLang,
}: {
  lang: Language
  switchLang: (to: Language) => void
}) {
  const fr = lang === 'fr'
  const [open, setOpen] = useState(false)
  const toggle = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    const close = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
        toggle.current?.focus()
      }
    }
    document.addEventListener('keydown', close)
    return () => document.removeEventListener('keydown', close)
  }, [open])
  return (
    <header>
      <a className="skip" href="#content">
        {fr ? 'Aller au contenu' : 'Skip to content'}
      </a>
      <div className="wrap header">
        <a
          className="brand"
          href="#top"
          aria-label={fr ? 'IAD · Accueil, Ismaila Amadou DEH' : 'IAD · Home, Ismaila Amadou DEH'}
          onClick={() => setOpen(false)}
        >
          <img width="46" height="46" src="./iad.svg" alt="" />
          IAD
        </a>
        <div className="tools">
          <div className="languages">
            {(['en', 'fr'] as const).map((l) => (
              <button
                key={l}
                lang={l}
                aria-label={l === 'en' ? 'EN · English' : 'FR · Français'}
                aria-pressed={lang === l}
                onClick={() => switchLang(l)}
              >
                {l.toUpperCase()}
              </button>
            ))}
          </div>
          <CV fr={fr} />
          <button
            className="menu"
            ref={toggle}
            aria-controls="nav"
            aria-expanded={open}
            aria-label={fr ? 'Menu principal' : 'Main menu'}
            onClick={() => setOpen(!open)}
          >
            <svg
              width="24"
              height="24"
              aria-hidden="true"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d={open ? 'M4 4l16 16M20 4 4 20' : 'M1 8h22M1 16h22'} />
            </svg>
          </button>
        </div>
        <nav
          id="nav"
          aria-label={fr ? 'Navigation principale' : 'Main navigation'}
          className={open ? 'expanded' : ''}
          onClick={() => setOpen(false)}
        >
          {Object.entries(sections).map(([id, name]) => (
            <a key={id} href={'#' + id}>
              {name[fr ? 1 : 0]}
            </a>
          ))}
          <CV fr={fr} />
        </nav>
      </div>
    </header>
  )
}
export function Hero({ fr, openCat }: { fr: boolean; openCat: () => void }) {
  return (
    <section className="hero wrap" aria-labelledby="name">
      <div>
        <p className="label opportunity">
          {fr ? 'Recherche de stage M2' : 'Seeking an M2 internship'}
        </p>
        <h1 id="name">
          Ismaila Amadou{' '}
          <span>
            DEH<b>.</b>
          </span>
        </h1>
        <p className="field">{fr ? 'M2 Physique fondamentale' : 'M2 in Fundamental Physics'}</p>
        <p className="subject">
          {fr ? 'Théories Quantiques' : 'Quantum Theories'} · Université de Tours
        </p>
        <p className="dates">
          {fr
            ? 'Dès le 1er février 2027 · 5 à 6 mois · Europe'
            : 'From 1 February 2027 · 5–6 months · Europe'}
        </p>
        <div className="actions">
          <a className="button solid" href="#projects">
            {fr ? 'Voir les projets' : 'View projects'} <Arrow />
          </a>
          <a className="button" href="#lab">
            Quantum Lab <Arrow up />
          </a>
        </div>
      </div>
      <a href="#cat" className="wigner" onClick={openCat}>
        <img
          src="./wigner.webp"
          srcSet="./wigner-small.webp 900w, ./wigner.webp 1750w"
          sizes="(max-width: 760px) 90vw, (min-width:1440px) 660px, 47vw"
          width="1750"
          height="1415"
          fetchPriority="high"
          alt={
            fr
              ? 'Deux pics et des franges d’interférence au centre du plan de phase'
              : 'Two peaks with interference fringes at the centre of phase space'
          }
        />
        <span className="caption">
          <span className="label">Fig. 01</span>
          {fr ? 'État chat · Fonction de Wigner' : 'Cat state · Wigner function'} <Arrow up />
        </span>
      </a>
    </section>
  )
}
