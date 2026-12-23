import { useEffect, useState } from 'react'
import { Arrow } from './ui'
import { Slider, linePath } from './figures'
import { sidebandRatio, wignerCut } from './projectMath'
import { github } from './locales'

function Cat({ fr }: { fr: boolean }) {
  const [alpha, set] = useState(2)
  return (
    <figure className="demo">
      <p className="label">{fr ? 'Fonction de Wigner à x = 0' : 'Wigner function at x = 0'}</p>
      <svg
        viewBox="0 0 510 290"
        role="img"
        aria-label={
          fr
            ? 'Coupe de la fonction de Wigner de l’état chat pair'
            : 'Wigner cross-section for the even cat state'
        }
      >
        {[-0.3, 0, 0.3].map((v) => (
          <g key={v} transform={'translate(0 ' + (140 - v * 360) + ')'}>
            <path d="M56 0H480" stroke={v ? '#c5d0d5' : '#8298ac'} />
            <text x="45" y="6" textAnchor="end">
              {String(v).replace('.', fr ? ',' : '.')}
            </text>
          </g>
        ))}
        {[-3, -2, -1, 0, 1, 2, 3].map((p) => (
          <text key={p} x={268 + 70 * p} y="277" textAnchor="middle">
            {p}
          </text>
        ))}
        <text x="490" y="145">
          p
        </text>
        <path
          d={linePath(430, (t) => [58 + 420 * t, 140 - wignerCut(alpha, 6 * t - 3) * 360])}
          fill="none"
          stroke="currentColor"
          strokeWidth="2.6"
        />
      </svg>
      <Slider fr={fr} name="α" value={alpha} max={3} step={0.1} change={set} digits={1} />
      <figcaption>
        {fr
          ? 'État chat pair. Les valeurs négatives révèlent les interférences quantiques.'
          : 'Even cat state. Negative values reveal quantum interference.'}
      </figcaption>
    </figure>
  )
}

function Ion({ fr }: { fr: boolean }) {
  const [n, set] = useState(1)
  const ratio = sidebandRatio(n)
  return (
    <figure className="demo">
      <p className="label">
        {fr ? 'Bandes latérales · mode thermique' : 'Sidebands · thermal mode'}
      </p>
      <svg viewBox="0 0 470 250" aria-hidden="true">
        {[ratio, 1].map((r, i) => (
          <g key={i} transform={'translate(' + (i ? 320 : 150) + ' 200)'}>
            <rect
              x="-32"
              y={-160 * r}
              width="64"
              height={160 * r}
              fill={i ? '#29527b' : '#a64235'}
            />
            <text y="29" textAnchor="middle">
              {i ? (fr ? 'Bleue' : 'Blue') : fr ? 'Rouge' : 'Red'}
            </text>
          </g>
        ))}
        <path d="M50 200H420" stroke="currentColor" />
      </svg>
      <Slider
        name={fr ? 'Phonons moyens' : 'Mean phonons'}
        value={n}
        max={5}
        step={0.1}
        change={set}
        digits={1}
        fr={fr}
      />
      <figcaption>
        {fr ? 'Rapport rouge/bleue' : 'Red/blue ratio'} = n̄/(1 + n̄) ≈{' '}
        {ratio.toFixed(3).replace('.', fr ? ',' : '.')}.{' '}
        {fr ? 'Excitation faible et bandes résolues.' : 'Weak excitation and resolved sidebands.'}
      </figcaption>
    </figure>
  )
}

function Pendulum({ fr }: { fr: boolean }) {
  const [data, setData] = useState<number[][]>([]),
    [time, set] = useState(2)
  const [failed, fail] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    fetch('./pendulum.json', { signal: controller.signal })
      .then((r) => r.json())
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) fail(true)
      })
    return () => controller.abort()
  }, [])
  const frame = Math.round(time * 50)
  if (!data.length)
    return <p>{failed ? (fr ? 'Trajectoire indisponible' : 'Trajectory unavailable') : '…'}</p>
  const [x, y, u, v] = data[frame]
  return (
    <figure className="demo">
      <p className="label">{fr ? 'Trajectoire simulée · RK4' : 'Simulated trajectory · RK4'}</p>
      <svg
        viewBox="-2.4 -1.3 4.8 3.55"
        role="img"
        aria-label={(fr ? 'Pendule double à ' : 'Double pendulum at ') + time + ' s'}
      >
        <polyline
          stroke="var(--ochre)"
          strokeWidth=".019"
          fill="none"
          points={data
            .slice(0, frame + 1)
            .map((p) => p[2] + ',' + -p[3])
            .join(' ')}
        />
        <path
          d={`M0 0L${x} ${-y} ${u} ${-v}`}
          stroke="currentColor"
          fill="none"
          strokeWidth=".036"
        />
        <circle r=".055" />
        <circle cx={x} cy={-y} r=".1" fill="currentColor" />
        <circle cx={u} cy={-v} r=".1" fill="var(--gold)" />
      </svg>
      <Slider
        name={fr ? 'Temps' : 'Time'}
        unit=" s"
        value={time}
        max={8}
        step={0.02}
        change={set}
        digits={2}
        fr={fr}
      />
      <figcaption>
        {fr
          ? 'Départ au repos à 120° et −20°. Deux tiges de 1 m et deux masses de 1 kg, sans frottement.'
          : 'Released from rest at 120° and −20°. Two 1 m rods, two 1 kg masses and no friction.'}
      </figcaption>
    </figure>
  )
}
const folder = github + '/Ismaila/tree/main/projets/'
export function Projects({ fr }: { fr: boolean }) {
  const [active, set] = useState('cat')
  useEffect(() => {
    function openCat() {
      if (location.hash === '#cat') set('cat')
    }
    window.addEventListener('hashchange', openCat)
    document.querySelector('.wigner')?.addEventListener('click', openCat)
    return () => {
      window.removeEventListener('hashchange', openCat)
      document.querySelector('.wigner')?.removeEventListener('click', openCat)
    }
  }, [])
  const items = [
    {
      id: 'cat',
      title: fr ? 'Simulateur de qubit de chat' : 'Cat qubit simulator',
      topic: fr ? 'Optique quantique' : 'Quantum optics',
      problem: fr
        ? 'Comment distinguer une superposition de deux états cohérents d’un mélange statistique ?'
        : 'How can we tell a superposition of two coherent states from a statistical mixture?',
      method: fr
        ? 'Le calcul représente les états dans une base de Fock tronquée, puis évalue la fonction de Wigner. Une seconde méthode, fondée sur la parité déplacée, sert de référence pour vérifier le calcul.'
        : 'The simulation represents the states in a truncated Fock basis and computes the Wigner function. An independent calculation using displaced parity provides a numerical check.',
      tech: 'Python · NumPy · SciPy · Streamlit',
      url: github + '/cat-qubit-simulator',
      demo: <Cat fr={fr} />,
    },
    {
      id: 'ising',
      title: fr ? 'Modèle d’Ising 2D' : '2D Ising model',
      topic: fr ? 'Physique statistique' : 'Statistical physics',
      problem: fr
        ? 'Comment la température agit-elle sur l’ordre magnétique ?'
        : 'How does temperature change magnetic order?',
      method: fr
        ? 'Le code Python met à jour les spins en damier avec l’algorithme de Metropolis. Le suivi de l’énergie et de l’aimantation permet d’étudier l’effet de la taille finie du réseau.'
        : 'The Python model updates spins on alternating checkerboard sites with the Metropolis algorithm. It tracks energy and magnetisation to study finite-size effects.',
      tech: 'Python · NumPy · Monte Carlo',
      url: folder + '02-modele-ising-monte-carlo',
      demo: (
        <div className="demo ising-link">
          <h3>{fr ? 'Faire varier la température' : 'Vary the temperature'}</h3>
          <p>
            {fr
              ? 'Observer les domaines magnétiques sur une grille périodique dans l’adaptation interactive.'
              : 'Observe magnetic domains on a periodic lattice in the interactive adaptation.'}
          </p>
          <a className="inline" href="#lab-ising">
            Quantum Lab <Arrow />
          </a>
        </div>
      ),
    },
    {
      id: 'ion',
      title: fr ? 'Ion piégé' : 'Trapped ion',
      topic: fr ? 'Spectroscopie' : 'Spectroscopy',
      problem: fr
        ? 'Comment déduire le mouvement d’un ion de son spectre ?'
        : 'What does an ion’s spectrum tell us about its motion?',
      method: fr
        ? 'Le modèle couple les états internes de l’ion à son mouvement quantifié. Comparer les bandes latérales rouge et bleue donne accès au nombre moyen de phonons dans un mode thermique.'
        : 'The model couples the ion’s internal states to its quantised motion. Comparing red and blue sidebands reveals the mean phonon number of a thermal mode.',
      tech: 'Python · NumPy · SciPy',
      url: folder + '12-ion-piege-bandes-laterales',
      demo: <Ion fr={fr} />,
    },
    {
      id: 'pendulum',
      title: fr ? 'Pendule double' : 'Double pendulum',
      topic: fr ? 'Dynamique non linéaire' : 'Nonlinear dynamics',
      problem: fr
        ? 'Deux trajectoires initialement proches restent-elles voisines ?'
        : 'Do two trajectories that start close together stay close?',
      method: fr
        ? 'En L3, j’ai étudié le chaos du pendule double par résolution numérique. Le code intègre les équations avec Runge–Kutta d’ordre 4 et estime l’exposant de Lyapunov en suivant la séparation de deux trajectoires.'
        : 'In my final undergraduate year I studied chaos in the double pendulum numerically. The code integrates the equations with fourth-order Runge–Kutta and estimates a Lyapunov exponent from the separation of two trajectories.',
      tech: 'Python · NumPy · Matplotlib',
      url: folder + '01-pendule-double-chaos',
      demo: <Pendulum fr={fr} />,
    },
  ]
  return (
    <section id="projects" className="wrap band">
      <p className="label">{fr ? 'Sélection de travaux' : 'Selected work'}</p>
      <h2>{fr ? 'Projets' : 'Projects'}</h2>
      {items.map((item, i) => (
        <article id={item.id} key={item.id}>
          <h3>
            <button
              className="project-title"
              aria-expanded={active === item.id}
              aria-controls={'body-' + item.id}
              onClick={() => set(active === item.id ? '' : item.id)}
            >
              <span className="label">0{i + 1}</span>
              {item.title}
              <span className="topic">{item.topic}</span>
              <span aria-hidden="true">{active === item.id ? '−' : '+'}</span>
            </button>
          </h3>
          <div id={'body-' + item.id} hidden={active !== item.id}>
            {active === item.id && (
              <div className="project">
                <div>
                  <p className="problem">{item.problem}</p>
                  <p className="label">{fr ? 'Démarche' : 'Approach'}</p>
                  <p>{item.method}</p>
                  <p className="stack">{item.tech}</p>
                  <a className="button solid" href={item.url}>
                    {fr ? 'Voir le code' : 'View code'} <Arrow up />
                  </a>
                </div>
                {item.demo}
              </div>
            )}
          </div>
        </article>
      ))}
      <a className="inline" href={github + '/Ismaila/tree/main/projets'}>
        {fr ? 'Autres simulations sur GitHub' : 'More simulations on GitHub'} <Arrow up />
      </a>
    </section>
  )
}
