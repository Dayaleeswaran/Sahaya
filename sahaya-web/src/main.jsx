import { createRoot } from 'react-dom/client'
import './styles.css'

const root = createRoot(document.getElementById('root'))
const route = window.location.pathname.replace(/\/$/, '')

if (route === '/simulator') {
  window.history.replaceState(window.history.state, '', `/assistant${window.location.search}${window.location.hash}`)
}

if (route === '/assistant' || route === '/simulator') {
  document.body.classList.remove('intro-lock')
  document.title = 'Sahaya Assistant'
  const callFirst = new URLSearchParams(window.location.search).get('mode') === 'call'
  import('./features/assistant/AssistantPage.jsx').then(({ default: AssistantPage }) => {
    root.render(<AssistantPage callFirst={callFirst} />)
  })
} else if (route === '/officer') {
  document.body.classList.remove('intro-lock')
  document.title = 'Sahaya · Officer console'
  import('./features/officer/OfficerPage.jsx').then(({ default: OfficerPage }) => { root.render(<OfficerPage />) })
} else {
  import('./App.jsx').then(({ default: App }) => { root.render(<App />) })
}
