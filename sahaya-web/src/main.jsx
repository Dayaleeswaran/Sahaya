import { createRoot } from 'react-dom/client'
import './styles.css'

const root = createRoot(document.getElementById('root'))
const route = window.location.pathname.replace(/\/$/, '')

if (route === '/simulator') {
  document.body.classList.remove('intro-lock')
  document.title = 'Chat and call Sahaya'
  const callFirst = new URLSearchParams(window.location.search).get('mode') === 'call'
  import('./features/simulator/SimulatorPage.jsx').then(({ default: SimulatorPage }) => {
    root.render(<SimulatorPage callFirst={callFirst} />)
  })
} else {
  import('./App.jsx').then(({ default: App }) => { root.render(<App />) })
}
