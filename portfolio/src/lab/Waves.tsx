import { useEffect, useState } from 'react'
import { Slider, linePath } from '../figures'
import { Experiment, number, usePlayback, type Props } from './Experiment'
import { packet, slits } from './physics'

export function Wave({ fr }: Props) {
  const [t, setT] = useState(0),
    [k, setK] = useState(1.5)
  const { running, play } = usePlayback(() => setT((v) => Math.min(6, v + 0.05)), 60)
  useEffect(() => {
    if (t >= 6) play(false)
  }, [t, play])
  const { centre, sigma, density } = packet(t, k)
  const curve = linePath(360, (u) => [60 + 490 * u, 280 - density(-8 + 28 * u) * 600])
  return (
    <Experiment
      fr={fr}
      title={
        fr ? 'Où la particule peut-elle être détectée ?' : 'Where could the particle be detected?'
      }
      explain={
        fr
          ? 'Faites avancer le temps t. En unités réduites, le nombre d’onde moyen k₀ fixe la vitesse de groupe. Sa densité s’étale même dans le vide, car ses composantes de différentes impulsions ont des vitesses différentes.'
          : 'Advance time t. In these units, the mean wave number k₀ sets the group velocity. Even in free space the packet spreads because its momentum components travel at different speeds.'
      }
      limits={
        fr
          ? 'Particule libre non relativiste en 1D, état gaussien initial à incertitude minimale, ℏ = m = σ₀ = 1 et centre initial nul. La densité est normalisée sur la droite entière. Le graphique ne montre qu’une fenêtre finie.'
          : 'Free nonrelativistic particle in 1D, initially a minimum-uncertainty Gaussian with ℏ = m = σ₀ = 1 and centre zero. The density integrates to one on the full line. The plot only shows a finite window.'
      }
      equations={[
        '|ψ(x,t)|^2=\\frac{e^{-(x-k_0t)^2/(2σ_t^2)}}{\\sqrt{2π} σ_t}',
        'σ_t=\\sqrt{1+t^2/4}',
      ]}
      reset={() => {
        play(false)
        setT(0)
        setK(1.5)
      }}
      figure={
        <>
          <p className="label">{fr ? 'Densité de probabilité' : 'Probability density'} · |ψ|²</p>
          <svg
            viewBox="0 0 595 335"
            className="graph"
            role="img"
            aria-label={
              (fr ? 'Gaussienne centrée en ' : 'Gaussian centred at ') + number(centre, fr)
            }
          >
            {[0, 0.1, 0.2, 0.3, 0.4].map((y) => (
              <g key={y} transform={'translate(0 ' + (280 - 600 * y) + ')'}>
                <text x="44" y="6" textAnchor="end">
                  {number(y, fr, 1)}
                </text>
                <path d="M60 0H550" stroke="#b3c2c8" />
              </g>
            ))}
            {[-8, -4, 0, 4, 8, 12, 16, 20].map((x) => (
              <text key={x} x={60 + (x + 8) * 17.5} y="310" textAnchor="middle">
                {x}
              </text>
            ))}
            <text x="569" y="286">
              x
            </text>
            <path d={curve + 'L550 280H60Z'} fill="#c6d6e2" />
            <path d={curve} stroke="currentColor" fill="none" strokeWidth="3" />
            <path
              d={'M' + (60 + (centre + 8) * 17.5) + ' 25V280'}
              stroke="var(--gold)"
              strokeDasharray="5 6"
              strokeWidth="2"
            />
          </svg>
        </>
      }
    >
      <Slider
        fr={fr}
        name="t"
        value={t}
        max={6}
        step={0.05}
        digits={2}
        change={(v) => {
          play(false)
          setT(v)
        }}
      />
      <Slider fr={fr} name="k₀" value={k} max={2} step={0.1} digits={1} change={setK} />
      <button
        className="button solid"
        onClick={() => {
          if (t >= 6) setT(0)
          play(!running)
        }}
      >
        {running ? 'Pause' : fr ? 'Lancer' : 'Play'}
      </button>
      <div className="result" aria-live={running ? 'off' : 'polite'}>
        <span>
          {fr ? 'Position moyenne et écart type' : 'Mean position and standard deviation'}
        </span>
        <strong>⟨x⟩ = {number(centre, fr, 2)}</strong>
        <strong>σ ≈ {number(sigma, fr)}</strong>
      </div>
    </Experiment>
  )
}

export function Slits({ fr }: Props) {
  const [width, setWidth] = useState(8),
    [spacing, setD] = useState(32),
    [nm, setNm] = useState(550)
  const at = (u: number) => slits((u - 0.5) * 0.16, nm / 1000, width, spacing)
  return (
    <Experiment
      fr={fr}
      title={
        fr
          ? 'Qu’est-ce qui détermine l’écart entre les franges ?'
          : 'What sets the spacing between fringes?'
      }
      explain={
        fr
          ? 'À longueur d’onde λ fixée, écartez les fentes pour rapprocher les franges. La largeur de chaque fente fixe l’enveloppe de diffraction, en pointillés dorés.'
          : 'At fixed wavelength λ, move the slits further apart to bring the fringes closer together. Each slit’s width controls the diffraction envelope, shown as a dashed gold line.'
      }
      limits={
        fr
          ? 'Deux fentes identiques de largeur a, distantes de d entre leurs centres. Lumière monochromatique cohérente en incidence normale, champ lointain de Fraunhofer. L’intensité est relative au maximum central.'
          : 'Two identical slits of width a and centre spacing d. Coherent monochromatic light at normal incidence, Fraunhofer far field. Intensity is relative to the central peak.'
      }
      equations={['I/I_0=\\left(\\frac{\\sin(au)}{au}\\right)^2\\cos^2(du)', 'u=π\\sin(θ)/λ']}
      reset={() => {
        setWidth(8)
        setD(32)
        setNm(550)
      }}
      figure={
        <>
          <p className="label">{fr ? 'Intensité relative' : 'Relative intensity'} · I / I₀</p>
          <svg
            className="graph"
            viewBox="0 0 580 365"
            role="img"
            aria-label={
              fr
                ? 'Interférences symétriques sous une enveloppe de diffraction'
                : 'Symmetric interference under a diffraction envelope'
            }
          >
            <rect x="50" width="500" y="24" height="62" fill="currentColor" />
            {Array.from({ length: 500 }, (_, i) => (
              <rect
                key={i}
                x={50 + i}
                y="24"
                width="1.1"
                height="62"
                fill="#ffdb85"
                opacity={at((i + 0.5) / 500).intensity}
              />
            ))}
            {[0, 0.5, 1].map((y) => (
              <g key={y} transform={'translate(0 ' + (290 - 170 * y) + ')'}>
                <text textAnchor="end" x="41" y="6">
                  {number(y, fr, 1)}
                </text>
                <path d="M50 0H550" stroke="#b3c2c8" />
              </g>
            ))}
            <path
              d={linePath(900, (t) => [50 + t * 500, 290 - 170 * at(t).intensity])}
              stroke="currentColor"
              strokeWidth="2.3"
              fill="none"
            />
            <path
              d={linePath(400, (t) => [50 + t * 500, 290 - 170 * at(t).envelope])}
              stroke="var(--gold)"
              strokeDasharray="6 6"
              strokeWidth="2.4"
              fill="none"
            />
            {[-0.08, -0.04, 0, 0.04, 0.08].map((x) => (
              <text key={x} textAnchor="middle" x={300 + x * 3125} y="320">
                {number(x, fr, 2)}
              </text>
            ))}
            <text x="300" y="358" textAnchor="middle">
              sin θ
            </text>
          </svg>
        </>
      }
    >
      <Slider fr={fr} name="λ" value={nm} min={400} max={700} step={5} unit=" nm" change={setNm} />
      <Slider name="a" value={width} min={4} max={16} unit=" μm" change={setWidth} />
      <Slider name="d" value={spacing} min={20} max={60} unit=" μm" change={setD} />
      <div className="result" aria-live="polite">
        <span>
          {fr
            ? 'Période du facteur d’interférence sur l’axe sin θ'
            : 'Interference period on the sin θ axis'}
        </span>
        <strong>λ/d ≈ {number(nm / 1000 / spacing, fr, 5)}</strong>
      </div>
    </Experiment>
  )
}
