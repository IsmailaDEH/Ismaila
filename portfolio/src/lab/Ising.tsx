import { useMemo, useState } from 'react'
import { Slider } from '../figures'
import { Experiment, number, usePlayback, type Props } from './Experiment'
import { lattice, observables, sweep } from './physics'

function initial() {
  let state = lattice()
  for (let n = 0; n < 40; n++) state = sweep(state, 2.25)
  return state
}
export function Ising({ fr }: Props) {
  const [state, set] = useState(initial)
  const [temp, temperature] = useState(2.25)
  const { energy, magnetisation } = observables(state)
  const step = () => set((prev) => sweep(prev, temp))
  const { running, play } = usePlayback(step, 110)
  const path = useMemo(
    () =>
      Array.from(state.spins, (v, i) =>
        v === 1 ? 'M' + (i % state.side) + ' ' + Math.floor(i / state.side) + 'h1v1h-1Z' : '',
      ).join(''),
    [state],
  )
  return (
    <Experiment
      fr={fr}
      title={fr ? 'Quand les spins s’alignent-ils ?' : 'When do spins line up?'}
      explain={
        fr
          ? 'Augmentez la température puis lancez la simulation. Les fluctuations thermiques désorganisent les domaines de spins alignés. Refroidissez le réseau pour les voir se reformer.'
          : 'Raise the temperature and run the simulation. Thermal fluctuations break up domains of aligned spins. Cool the lattice to see them form again.'
      }
      limits={
        fr
          ? 'Modèle classique sur un réseau périodique de 48 × 48 spins, couplage ferromagnétique J > 0 et champ nul. Un balayage effectue N essais de Metropolis avec remise. Le temps Monte Carlo ne représente pas une durée physique. Les valeurs instantanées peuvent être hors équilibre.'
          : 'Classical model on a periodic 48 × 48 lattice, ferromagnetic coupling J > 0 and zero field. One sweep makes N Metropolis attempts with replacement. Monte Carlo time has no direct physical duration. The instantaneous values may be out of equilibrium.'
      }
      equations={[
        'H=-J\\sum_{\\langle i,j\\rangle}s_i s_j,\\quad s_i=\\pm1',
        'm=\\tfrac{1}{N}\\sum_i s_i',
        'P_{\\rm flip}=\\min(1,e^{-Δ E/(k_B T)})',
      ]}
      reset={() => {
        play(false)
        temperature(2.25)
        set(initial())
      }}
      figure={
        <>
          <p className="label">{fr ? 'Réseau de spins' : 'Spin lattice'} · 48 × 48</p>
          <svg
            viewBox="0 0 48 48"
            className="grid-spin"
            shapeRendering="crispEdges"
            role="img"
            aria-label={
              (fr ? 'Aimantation par spin ' : 'Magnetisation per spin ') + number(magnetisation, fr)
            }
          >
            <rect width="48" height="48" fill="#eed8aa" />
            <path d={path} fill="currentColor" />
          </svg>
          <div className="legend">
            <span>+1</span>
            <span>−1</span>
            <span>
              {state.sweeps} {fr ? 'balayages' : 'sweeps'}
            </span>
          </div>
        </>
      }
    >
      <Slider
        fr={fr}
        name="kʙT / J"
        min={0.25}
        max={5}
        step={0.05}
        digits={2}
        value={temp}
        change={temperature}
      />
      <div className="actions">
        <button className="button solid" onClick={() => play(!running)}>
          {running ? 'Pause' : fr ? 'Lancer' : 'Run'}
        </button>
        <button
          className="button"
          onClick={() => {
            play(false)
            step()
          }}
        >
          {fr ? 'Un balayage' : 'One sweep'}
        </button>
      </div>
      <div className="result" aria-live={running ? 'off' : 'polite'}>
        <span>{fr ? 'Énergie par spin en unités de J' : 'Energy per spin in units of J'}</span>
        <strong>E/(NJ) ≈ {number(energy, fr)}</strong>
        <span>{fr ? 'Aimantation par spin' : 'Magnetisation per spin'}</span>
        <strong>m ≈ {number(magnetisation, fr)}</strong>
      </div>
    </Experiment>
  )
}
