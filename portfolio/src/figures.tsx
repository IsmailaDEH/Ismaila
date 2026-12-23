import { useId } from 'react'

export function Slider({
  name,
  value,
  min = 0,
  max,
  step = 1,
  change,
  unit = '',
  digits = 0,
  fr = false,
}: {
  name: string
  value: number
  min?: number
  max: number
  step?: number
  change: (x: number) => void
  unit?: string
  digits?: number
  fr?: boolean
}) {
  const id = useId()
  const display = value.toFixed(digits).replace('.', fr ? ',' : '.') + unit
  return (
    <div className="slider">
      <label htmlFor={id}>{name}</label>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => change(e.currentTarget.valueAsNumber)}
        aria-valuetext={display}
      />
      <span>{display}</span>
    </div>
  )
}

export function Singlet({ fr, a = 0, b = 45 }: { fr: boolean; a?: number; b?: number }) {
  return (
    <svg
      viewBox="0 0 555 270"
      className="singlet"
      role="img"
      aria-label={
        fr
          ? `Singulet de spin. Alice mesure à ${a}°, Bob à ${b}°.`
          : `Spin singlet. Alice measures at ${a}°, Bob at ${b}°.`
      }
    >
      {[a, b].map((angle, i) => (
        <g key={i} transform={'translate(' + (i ? 455 : 100) + ' 128)'}>
          <circle r="78" fill="none" stroke="#90a5b4" />
          <path d="M0 -89V89M-89 0H89" stroke="#7894aa" strokeDasharray="4 5" />
          <path
            transform={'rotate(' + angle + ')'}
            d="M0 72V-72m-6 10 6-10 6 10"
            stroke="currentColor"
            fill="none"
            strokeWidth="3"
          />
          <circle r="5" fill="currentColor" />
          <text
            y="127"
            textAnchor="middle"
            fill="currentColor"
            fontFamily="var(--serif)"
            fontSize="24"
          >
            {i ? 'Bob' : 'Alice'} · {angle}°
          </text>
        </g>
      ))}
      <path
        d="M186 128h183m-175-7-8 7 8 7m167-14 8 7-8 7"
        fill="none"
        stroke="var(--ochre)"
        strokeWidth="2"
      />
      <circle cx="277.5" cy="128" r="25" fill="currentColor" />
      <text
        x="277"
        y="136"
        textAnchor="middle"
        fill="white"
        fontFamily="var(--serif)"
        fontSize="24"
      >
        Ψ⁻
      </text>
    </svg>
  )
}

export function linePath(n: number, point: (fraction: number) => [number, number]) {
  return Array.from(
    { length: n + 1 },
    (_, i) =>
      (i ? 'L' : 'M') +
      point(i / n)
        .map((v) => v.toFixed(2))
        .join(' '),
  ).join('')
}
