'use client';
import { useState } from 'react';
import { useApp } from './AppProvider';
import { api } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

const rad = d => (d * Math.PI) / 180;
/** Haversine distance in km. */
const km = (a, b) => 12742 * Math.asin(Math.sqrt(Math.sin(rad(b.lat - a.lat) / 2) ** 2
  + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2));

export const useLocations = () => useLoad(() => api('/locations'));

export default function LocationPicker({ cities = [] }) {
  const { city, setCity, toast } = useApp();
  const [finding, setFinding] = useState(false);

  function nearMe() {
    if (!navigator.geolocation) return toast('This browser cannot share a location', true);
    setFinding(true);
    // the position never leaves the browser: we only compare it with the city list
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      setFinding(false);
      const here = { lat: coords.latitude, lon: coords.longitude };
      const best = cities.filter(c => c.lat !== null).map(c => ({ ...c, d: km(here, c) })).sort((a, b) => a.d - b.d)[0];
      if (!best || best.d > 150) return toast('No recorded prices near you yet', true);
      setCity(best.city);
      toast(`Showing ${best.city} (${Math.round(best.d)} km away)`);
    }, () => { setFinding(false); toast('Location permission was not given', true); }, { timeout: 10000 });
  }

  return (
    <div className="locate">
      <span aria-hidden="true">📍</span>
      <select id="city" value={city} onChange={e => setCity(e.target.value)} aria-label="City">
        <option value="">All India</option>
        {city && !cities.some(c => c.city === city) && <option value={city}>{city}</option>}
        {[...cities].sort((a, b) => a.city.localeCompare(b.city)).map(c => <option key={c.city} value={c.city}>{c.city} ({c.products})</option>)}
      </select>
      <button type="button" className="ghost sm" id="near" onClick={nearMe} disabled={finding}>{finding ? 'Finding…' : 'Near me'}</button>
    </div>
  );
}
