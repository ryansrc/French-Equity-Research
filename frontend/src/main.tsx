import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

// Capture runtime JS errors so they are visible instead of a blank page.
window.onerror = (msg, url, line, col, error) => {
  const el = document.getElementById('root');
  if (el) {
    el.innerHTML = `<div style="padding:2rem;color:#b91c1c;font-family:monospace;white-space:pre-wrap;background:#fee2e2;border:1px solid #ef4444;border-radius:.75rem;">JS Error: ${msg}\n${url}:${line}:${col}</div>`;
  }
  console.error('FER JS error:', msg, url, line, col, error);
  return false;
};

window.onunhandledrejection = (event) => {
  const el = document.getElementById('root');
  if (el) {
    el.innerHTML = `<div style="padding:2rem;color:#b91c1c;font-family:monospace;white-space:pre-wrap;background:#fee2e2;border:1px solid #ef4444;border-radius:.75rem;">Unhandled promise rejection: ${event.reason}</div>`;
  }
  console.error('FER unhandled rejection:', event.reason);
};

try {
  const rootEl = document.getElementById('root');
  if (!rootEl) {
    throw new Error('root element not found in DOM');
  }
  ReactDOM.createRoot(rootEl).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
} catch (e) {
  const el = document.getElementById('root');
  if (el) {
    el.innerHTML = `<div style="padding:2rem;color:#b91c1c;font-family:monospace;white-space:pre-wrap;background:#fee2e2;border:1px solid #ef4444;border-radius:.75rem;">Mount error: ${e instanceof Error ? e.message : String(e)}</div>`;
  }
  console.error('FER mount error:', e);
}
