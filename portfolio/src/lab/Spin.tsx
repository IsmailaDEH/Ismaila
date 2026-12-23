import { useState } from 'react'
import { Slider, Singlet } from '../figures'
import { Experiment, number, type Props } from './Experiment'
import { singlet, chsh, qubit } from './physics'

const initialAngles: [number, number, number, number] = [0, 90, 45, 135]
export function CHSH({ fr }: Props) {
  const [angles, set] = useState(initialAngles)
  const [a, ap, b, bp] = angles
  const S = chsh(...angles)
  return (
    <Experiment
      fr={fr}
      title={
        fr
          ? 'Un singulet peut-il violer l’inégalité CHSH ?'
          : 'Can a singlet violate the CHSH inequality?'
      }
      explain={
        fr
          ? 'Alice et Bob choisissent chacun entre deux axes de mesure du spin. Variez les angles pour comparer la prédiction quantique à la borne des modèles locaux à variables cachées.'
          : 'Alice and Bob each choose between two spin measurement axes. Change the angles to compare the quantum prediction with the bound for local hidden-variable models.'
      }
      limits={
        fr
          ? 'Deux spins ½ dans un état singulet, axes coplanaires et détecteurs idéaux. Le dessin montre la première paire d’axes. Les quatre corrélations sont des espérances théoriques. Un échantillon fini fluctuerait.'
          : 'Two spin-½ particles in a singlet, coplanar axes and ideal detectors. The diagram shows the first pair of axes. All four correlations are exact expectations. A finite sample would fluctuate.'
      }
      equations={[
        'S=E(a,b)-E(a,b^\\prime)',
        '\\qquad + E(a^\\prime,b)+E(a^\\prime,b^\\prime)',
        'E(α,β)=-\\cos(α-β)',
      ]}
      reset={() => set(initialAngles)}
      figure={
        <>
          <p className="label">{fr ? 'Singulet de spin' : 'Spin singlet'}</p>
          <Singlet fr={fr} a={a} b={b} />
          <div className="pairs">
            {[
              [a, b],
              [a, bp],
              [ap, b],
              [ap, bp],
            ].map(([x, y], i) => (
              <span key={i}>
                {['E(a,b)', 'E(a,b′)', 'E(a′,b)', 'E(a′,b′)'][i]} = {number(singlet(x, y), fr)}
              </span>
            ))}
          </div>
        </>
      }
    >
      {angles.map((value, i) => (
        <Slider
          key={i}
          name={['a', 'a′', 'b', 'b′'][i]}
          unit="°"
          max={180}
          value={value}
          change={(v) => {
            const next = angles.slice() as typeof angles
            next[i] = v
            set(next)
          }}
        />
      ))}
      <div className="result" aria-live="polite">
        <span>{fr ? 'Prédiction quantique' : 'Quantum prediction'}</span>
        <strong>
          |S|{' '}
          {Math.abs(Math.abs(S) - Math.SQRT2 * 2) < 1e-10
            ? '= 2√2'
            : '≈ ' + number(Math.abs(S), fr)}
        </strong>
        <span>
          {fr ? 'Borne locale' : 'Local bound'} |S| ≤ 2 ·{' '}
          {Math.abs(S) > 2 + 1e-10
            ? fr
              ? 'dépassée'
              : 'exceeded'
            : fr
              ? 'respectée'
              : 'satisfied'}
        </span>
      </div>
    </Experiment>
  )
}

// Orthographic projection, with the line of sight tilted above the equator.
function project(x: number, y: number, z: number) {
  const q = (x + y) / Math.SQRT2
  return [220 + (132 * (y - x)) / Math.SQRT2, 190 + 132 * (0.36 * q - Math.sqrt(1 - 0.36 ** 2) * z)]
}
export function Bloch({ fr }: Props) {
  const [theta, setT] = useState(60),
    [phi, setP] = useState(135)
  const { x, y, z, p0, p1 } = qubit(theta, phi)
  const [u, v] = project(x, y, z),
    [i, j] = project(x, y, 0)
  const vector = [x, y, z].map((n) => number(n, fr, 2)).join('  ·  ')
  return (
    <Experiment
      fr={fr}
      title={fr ? 'Comment orienter un qubit ?' : 'Where does a qubit point?'}
      explain={
        fr
          ? 'L’angle polaire θ règle les probabilités de mesure dans la base de calcul. La phase relative φ fait tourner le vecteur autour de z sans changer ces probabilités.'
          : 'The polar angle θ sets the measurement probabilities in the computational basis. The relative phase φ rotates the vector about z without changing those probabilities.'
      }
      limits={
        fr
          ? 'État pur normalisé, sans bruit. La phase globale est omise. Les états mixtes se placeraient à l’intérieur de la sphère. La figure est une projection orthographique.'
          : 'A normalised pure state without noise. Global phase is omitted. Mixed states would lie inside the sphere. The diagram uses orthographic projection.'
      }
      equations={[
        '|ψ\\rangle=\\cos(θ/2)|0\\rangle',
        '\\quad + e^{iφ}\\sin(θ/2)|1\\rangle',
        'P(0)=\\cos^2(θ/2)',
      ]}
      reset={() => {
        setT(60)
        setP(135)
      }}
      figure={
        <>
          <p className="label">{fr ? 'Sphère de Bloch' : 'Bloch sphere'}</p>
          <svg
            className="graph sphere"
            viewBox="0 0 440 380"
            role="img"
            aria-label={'(x, y, z) = ' + vector}
          >
            <g fill="none" stroke="#7d95aa" strokeWidth="1.3">
              <circle cx="220" cy="190" r="132" />
              <ellipse cx="220" cy="190" rx="132" ry={132 * 0.36} strokeDasharray="5 4" />
              {[
                [1, 0, 0],
                [0, 1, 0],
                [0, 0, 1],
              ].map(([x, y, z], i) => {
                const [x1, y1] = project(1.38 * x, 1.38 * y, 1.35 * z)
                return (
                  <g key={i}>
                    <line x1={440 - x1} y1={380 - y1} x2={x1} y2={y1} />
                    <text x={x1} y={y1 - 7} textAnchor="middle">
                      {['x', 'y', '|0⟩'][i]}
                    </text>
                  </g>
                )
              })}
              <text x="220" y="376" textAnchor="middle">
                |1⟩
              </text>
              <path d={`M220 190L${i} ${j} ${u} ${v}`} strokeDasharray="4 4" />
              <path d={`M220 190L${u} ${v}`} stroke="currentColor" strokeWidth="3.5" />
            </g>
            <circle cx={u} cy={v} r="7" fill="var(--gold)" />
          </svg>
          <div className="vector">(x, y, z) = {vector}</div>
        </>
      }
    >
      <Slider name="θ" max={180} value={theta} unit="°" change={setT} />
      <Slider name="φ" max={360} value={phi} unit="°" change={setP} />
      <div className="actions presets">
        {[
          [0, 0],
          [180, 0],
          [90, 0],
          [90, 90],
        ].map(([t, p], i) => (
          <button
            className="button"
            key={i}
            onClick={() => {
              setT(t)
              setP(p)
            }}
          >
            {['|0⟩', '|1⟩', '|+⟩', '|+i⟩'][i]}
          </button>
        ))}
      </div>
      <div className="result" aria-live="polite">
        <span>{fr ? 'Mesure suivant z' : 'Measurement along z'}</span>
        <strong>P(0) ≈ {number(p0, fr)}</strong>
        <strong>P(1) ≈ {number(p1, fr)}</strong>
      </div>
    </Experiment>
  )
}
