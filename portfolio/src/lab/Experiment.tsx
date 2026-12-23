import { type ReactNode, memo, useEffect, useRef, useState } from 'react'
import { renderToString } from 'katex'
import 'katex/dist/katex.min.css'

export type Props = { fr: boolean }
type Data = Props & {
  title: string
  explain: string
  figure: ReactNode
  children: ReactNode
  limits: string
  equations: string[]
  reset: () => void
}

const Equation = memo(function Equation({ source }: { source: string }) {
  return (
    <div
      className="equation"
      dangerouslySetInnerHTML={{
        __html: renderToString(source, { displayMode: true, fleqn: true }),
      }}
    />
  )
})
export function Experiment({
  fr,
  title,
  explain,
  figure,
  children,
  limits,
  equations,
  reset,
}: Data) {
  return (
    <div className="experiment">
      <h3>{title}</h3>
      <p>{explain}</p>
      <div className="bench">
        <div className="display">{figure}</div>
        <div className="controls">
          <div className="toolbar">
            <p className="label">{fr ? 'Paramètres' : 'Parameters'}</p>
            <button className="reset" onClick={reset}>
              {fr ? 'Réinitialiser' : 'Reset'}
            </button>
          </div>
          {children}
        </div>
      </div>
      <div className="notes">
        <div>
          <h4>{fr ? 'Le modèle' : 'The model'}</h4>
          {equations.map((eq) => (
            <Equation key={eq} source={eq} />
          ))}
        </div>
        <div>
          <h4>{fr ? 'Hypothèses et limites' : 'Assumptions & limits'}</h4>
          <p>{limits}</p>
        </div>
      </div>
    </div>
  )
}
export function usePlayback(tick: () => void, delay: number) {
  const [running, play] = useState(false)
  const latest = useRef(tick)
  useEffect(() => {
    latest.current = tick
  })
  useEffect(() => {
    if (!running) return
    const timer = setInterval(() => latest.current(), delay)
    const stop = () => {
      if (document.hidden) play(false)
    }
    document.addEventListener('visibilitychange', stop)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', stop)
    }
  }, [running, delay])
  return { running, play }
}
export const number = (x: number, fr: boolean, digits = 3) =>
  (Math.abs(x) < 0.5 * 10 ** -digits ? 0 : x).toFixed(digits).replace('.', fr ? ',' : '.')
