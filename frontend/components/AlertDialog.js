'use client';
import { useState } from 'react';
import { createPortal } from 'react-dom';
import { useApp } from './AppProvider';
import { inr } from '@/lib/api';

/** Ask for the price to watch for. The alert is kept on this device and checked when the site is opened. */
export default function AlertDialog({ item, onClose }) {
  const { alerts, setAlert, toast } = useApp();
  const current = alerts.find(a => a.id === item.id);
  const [target, setTarget] = useState(current?.target ?? Math.max(1, Math.floor((item.lowest_price || 0) * 0.95)));
  const save = e => { e.preventDefault(); setAlert(item.id, +target); toast(`Alert set: ${inr(+target)} or less`); onClose(); };
  // drawn on <body>: inside a card, its hover transform would trap the fixed overlay
  return createPortal(
    <div className="modal" role="dialog" aria-modal="true" aria-label="Set a price alert" onClick={onClose} onKeyDown={e => e.key === 'Escape' && onClose()}>
      <form className="card stack dialog" onClick={e => e.stopPropagation()} onSubmit={save}>
        <h2>Price alert</h2>
        <p className="mut">{item.name} · now from {inr(item.lowest_price)}</p>
        <label>Tell me when it is this price or less (₹)<input type="number" min="1" step="0.5" required autoFocus value={target} onChange={e => setTarget(e.target.value)} /></label>
        <p className="mut">Checked each time you open this site. No email or notification is sent.</p>
        <div className="row">
          <button>Save alert</button>
          {current && <button type="button" className="red" onClick={() => { setAlert(item.id, 0); onClose(); }}>Remove</button>}
          <button type="button" className="ghost" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </div>,
    document.body,
  );
}
