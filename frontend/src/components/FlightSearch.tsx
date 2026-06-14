import { useState } from 'react';

const API_BASE = 'http://localhost:8000';

interface Coordinate {
  lat: number;
  lng: number;
}

interface FlightPath {
  path: string[];
  airport_names: string[];
  coordinates: Coordinate[];
  from: string;
  to: string;
  stops: number;
  airlines: string[];
  total_distance?: number;
}

// Komponent otrzymuje funkcję onSelectFlight, którą wywoła po kliknięciu w wynik
export default function FlightSearch({ onSelectFlight }: { onSelectFlight: (f: FlightPath) => void }) {
  const [source, setSource] = useState('WAW');
  const [destination, setDestination] = useState('LHR');
  const [maxStops, setMaxStops] = useState(2);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<FlightPath[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const searchFlights = async () => {
    setLoading(true);
    setError(null);
    setResults(null);
    try {
      const res = await fetch(`${API_BASE}/flights/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source, destination, max_stops: maxStops }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Błąd wyszukiwania');
      setResults(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Pola wyszukiwania */}
      <div className="grid grid-cols-1 gap-3">
        <input
          type="text"
          placeholder="Skąd? (np. WAW lub Warsaw)"
          value={source}
          onChange={(e) => setSource(e.target.value.toUpperCase())}
          className="border rounded-lg px-4 py-2"
        />
        <input
          type="text"
          placeholder="Dokąd? (np. LHR lub London)"
          value={destination}
          onChange={(e) => setDestination(e.target.value.toUpperCase())}
          className="border rounded-lg px-4 py-2"
        />
        <input
          type="number"
          value={maxStops}
          onChange={(e) => setMaxStops(Number(e.target.value))}
          placeholder="Max przesiadek"
          className="border rounded-lg px-4 py-2"
        />
      </div>

      <button
        onClick={searchFlights}
        disabled={loading}
        className="w-full bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700 transition"
      >
        {loading ? 'Szukam...' : 'Szukaj lotów'}
      </button>

      {error && <div className="p-3 bg-red-100 text-red-700 rounded text-sm">{error}</div>}

      {/* Lista wyników */}
      <div className="space-y-2 mt-4">
        {results?.map((flight, idx) => (
          <div
            key={idx}
            // To jest kluczowy moment: kliknięcie wywołuje funkcję onSelectFlight,
            // która przekazuje obiekt lotu do App.tsx, a ta do FlightMap
            onClick={() => onSelectFlight(flight)}
            className="p-4 border border-gray-200 rounded-lg cursor-pointer hover:border-blue-500 hover:bg-blue-50 transition shadow-sm"
          >
            <div className="font-bold text-gray-800">{flight.from} ➔ {flight.to}</div>
            <div className="text-sm text-gray-600">
              {flight.stops} przesiadki | ~{flight.total_distance} km
            </div>
            <div className="text-xs text-gray-500 truncate mt-1">
              {flight.airlines.join(', ')}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
