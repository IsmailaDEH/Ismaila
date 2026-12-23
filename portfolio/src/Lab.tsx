import { lazy, Suspense, useEffect, useRef, useState } from 'react'

const Models = lazy(() => import('./lab/Models'))
const names = {
  ising: ['2D Ising', 'Ising 2D'],
  wave: ['Wave packet', 'Paquet d’ondes'],
  slits: ['Double slit', 'Double fente'],
  bloch: ['Bloch sphere', 'Sphère de Bloch'],
  chsh: ['CHSH test', 'Test CHSH'],
}
type Key = keyof typeof names
function selection(): Key {
  const hash = location.hash.slice(5)
  return Object.hasOwn(names, hash) ? (hash as Key) : 'ising'
}

export function Lab({ fr }: { fr: boolean }) {
  const [selected, select] = useState(selection)
  const [load, setLoad] = useState(location.hash.startsWith('#lab'))
  const section = useRef<HTMLElement>(null)
  useEffect(() => {
    const target = section.current!
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting) {
          setLoad(true)
          observer.disconnect()
        }
      },
      { rootMargin: '500px' },
    )
    observer.observe(target)
    function followHash() {
      if (location.hash.startsWith('#lab')) {
        select(selection())
        setLoad(true)
        target.scrollIntoView()
      }
    }
    if (location.hash.startsWith('#lab')) followHash()
    window.addEventListener('hashchange', followHash)
    return () => {
      observer.disconnect()
      window.removeEventListener('hashchange', followHash)
    }
  }, [])
  const loading = (
    <p role="status" style={{ minHeight: '46rem' }}>
      {fr ? 'Chargement du laboratoire…' : 'Loading laboratory…'}
    </p>
  )
  return (
    <section ref={section} id="lab" className="wrap band">
      {Object.keys(names).map((id) => (
        <span key={id} id={'lab-' + id} className="lab-anchor" />
      ))}
      <p className="label">{fr ? 'Physique interactive' : 'Interactive physics'}</p>
      <h2>Quantum Lab</h2>
      <p>
        {fr
          ? 'Choisissez un modèle, réglez ses paramètres et observez les prédictions.'
          : 'Choose a model, adjust its parameters and see how the predictions change.'}
      </p>
      <div
        className="model-selector"
        role="group"
        aria-label={fr ? 'Modèle physique' : 'Physics model'}
      >
        {Object.entries(names).map(([id, name], i) => (
          <button
            key={id}
            aria-pressed={id === selected}
            onClick={() => {
              select(id as Key)
              setLoad(true)
              history.replaceState(null, '', '#lab-' + id)
            }}
          >
            <span>0{i + 1}</span> {name[fr ? 1 : 0]}
          </button>
        ))}
      </div>
      {load ? (
        <Suspense fallback={loading}>
          <Models id={selected} fr={fr} />
        </Suspense>
      ) : (
        <div style={{ minHeight: '46rem' }} />
      )}
    </section>
  )
}
