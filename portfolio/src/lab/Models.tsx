import { Ising } from './Ising'
import { CHSH, Bloch } from './Spin'
import { Slits, Wave } from './Waves'
import './lab.css'
const experiments = { ising: Ising, wave: Wave, slits: Slits, bloch: Bloch, chsh: CHSH }

export default function Models({ id, fr }: { id: keyof typeof experiments; fr: boolean }) {
  const Model = experiments[id]
  return <Model fr={fr} />
}
