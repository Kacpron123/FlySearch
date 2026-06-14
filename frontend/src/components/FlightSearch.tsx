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

export default function FlightSearch({ onSelectFlight }: { onSelectFlight: (f: FlightPath) => void }) {
  const [source, setSource] = useState('WAW');
  const [destination, setDestination] = useState('LHR');
  const [maxStops, setMaxStops] = useState(2);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<FlightPath[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);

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

      <div className="space-y-2 mt-4">
        {results?.map((flight, idx) => (
          <div
            key={idx}
            onClick={() => {
              onSelectFlight(flight);
              setSelectedIdx(idx);
            }}
            className={`p-4 border rounded-lg cursor-pointer transition shadow-sm ${
                selectedIdx === idx
                  ? 'border-blue-500 bg-blue-100 ring-2 ring-blue-200'
                  : 'border-gray-200 bg-white hover:border-blue-300'
              }`}
          >
            <div className="font-bold text-gray-800">{flight.from} ➔ {flight.to}</div>
            <div className="text-sm text-gray-600">
              {flight.stops} transits | ~{flight.total_distance} km
            </div>
            {flight.stops > 0 ? (
                <div className="text-xs text-blue-600 mt-2">
                Transits: {
                    flight.airport_names.slice(1, -1).join(', ')
                  }
                </div>
              ) : (
                <div className="text-xs text-green-300 mt-2">Direct Flight</div>
              )}
          </div>
        ))}
      </div>
    </div>
  );
}
