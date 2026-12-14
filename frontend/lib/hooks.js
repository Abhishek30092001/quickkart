'use client';
import { useCallback, useEffect, useRef, useState } from 'react';

/** Run an async loader; ignores out-of-order responses (fast typing) and exposes reload(). */
export function useLoad(loader, deps = [], delay = 0) {
  const [state, setState] = useState({ data: null, error: null });
  const seq = useRef(0);
  const reload = useCallback(() => {
    const mine = ++seq.current;
    return loader().then(
      data => mine === seq.current && setState({ data, error: null }),
      error => mine === seq.current && setState(s => ({ data: s.data, error: error.message })));
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const t = setTimeout(reload, delay); return () => clearTimeout(t); }, [reload, delay]);
  return { ...state, reload };
}
