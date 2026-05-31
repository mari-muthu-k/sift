import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { ToastProvider } from './components/Toast';
import App from './App';
import './index.css';

async function init() {
  try {
    const res = await fetch('/config.json');
    if (res.ok) {
      window.__APP_CONFIG__ = await res.json();
    }
  } catch {
    // fall back to defaults in base.ts
  }

  ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
      <BrowserRouter>
        <ToastProvider>
          <App />
        </ToastProvider>
      </BrowserRouter>
    </React.StrictMode>,
  );
}

init();
