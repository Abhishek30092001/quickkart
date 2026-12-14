'use client';
import { useEffect, useRef, useState } from 'react';
import { useApp } from './AppProvider';
import { api } from '@/lib/api';

const HELLO = 'Hi! Ask me about prices, in English or Hindi.';
const IDEAS = ['Where is milk cheapest?', 'Maggi ka rate kya hai?', 'Protein bar prices on Blinkit'];

export default function ChatWidget() {
  const { city } = useApp();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }); }, [messages, busy, open]);

  async function send(question) {
    const content = question.trim().slice(0, 500);
    if (!content || busy) return;
    const next = [...messages, { role: 'user', content }];
    setMessages(next); setText(''); setBusy(true);
    try {
      const recent = next.filter(m => !m.failed).slice(-8).map(({ role, content }) => ({ role, content: content.slice(0, 1500) }));
      const r = await api('/assistant/chat', { method: 'POST', body: { messages: recent, city } });
      setMessages(m => [...m, { role: 'assistant', content: r.reply, basic: r.source !== 'ai' }]);
    } catch (e) {
      setMessages(m => [...m, { role: 'assistant', content: e.message, failed: true }]);
    } finally { setBusy(false); }
  }

  return (
    <>
      {open && (
        <section className="chat card" role="dialog" aria-label="Shopping assistant" onKeyDown={e => e.key === 'Escape' && setOpen(false)}>
          <header><b>🤖 Shopping assistant</b><span className="mut">{city || 'All India'}</span><span className="sp" />
            <button className="ghost sm" aria-label="Close chat" onClick={() => setOpen(false)}>✕</button></header>
          <div className="msgs" aria-live="polite">
            <div className="msg assistant">{HELLO}</div>
            {!messages.length && IDEAS.map(i => <button key={i} className="idea" onClick={() => send(i)}>{i}</button>)}
            {messages.map((m, i) => <div key={i} className={`msg ${m.role}`}>{m.content}{m.basic && <small>basic answer · AI not available</small>}</div>)}
            {busy && <div className="msg assistant mut">Thinking…</div>}
            <div ref={end} />
          </div>
          <form onSubmit={e => { e.preventDefault(); send(text); }}>
            <input id="chat-text" value={text} maxLength={500} autoFocus onChange={e => setText(e.target.value)} placeholder="Ask about a product…" aria-label="Your question" />
            <button disabled={busy || !text.trim()}>Send</button>
          </form>
          <small className="mut note">Answers use this site’s data. Messages may be processed by an AI service.</small>
        </section>
      )}
      <button className="chat-fab" id="chat-open" aria-expanded={open} aria-label="Open shopping assistant" onClick={() => setOpen(o => !o)}>{open ? '✕' : '💬'}</button>
    </>
  );
}
