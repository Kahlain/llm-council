import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './inocta.css'
import './index.css'
import BoardApp from './BoardApp.jsx'

// The AI Board console (the rebuild). The legacy chat App.jsx stays in the tree
// for reference during the rebuild but is no longer mounted.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BoardApp />
  </StrictMode>,
)
