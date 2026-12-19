import '@fontsource-variable/newsreader';
import '@fontsource-variable/schibsted-grotesk';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createSource } from './api/createSource';
import { App } from './app/App';
import './styles/index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App source={createSource(window.location.search)} />
  </StrictMode>,
);
