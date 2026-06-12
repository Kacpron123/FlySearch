import { useState } from 'react';

const API_BASE = 'http://localhost:8000';

export default function FlightSearch() {
  const [source, setSource] = useState('WAW');
  const [destination, setDestination] = useState('LHR');
  const [maxStops, setMaxStops] = useState(2);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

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
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Błąd wyszukiwania');
      }
      const data = await res.json();
      setResults(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-xl shadow p-6">
      <div className="grid md:grid-cols-3 gap-4 mb-6">

        <div className="flex flex-col">
          <label className="text-sm text-gray-600 mb-1">
            Lotnisko źródłowe
          </label>
          <input
            type="text"
            placeholder="np. WAW"
            value={source}
            onChange={(e) => setSource(e.target.value.toUpperCase())}
            className="border rounded-lg px-4 py-2"
          />
        </div>

        <div className="flex flex-col">
          <label className="text-sm text-gray-600 mb-1">
            Lotnisko docelowe
          </label>
          <input
            type="text"
            placeholder="np. LHR"
            value={destination}
            onChange={(e) => setDestination(e.target.value.toUpperCase())}
            className="border rounded-lg px-4 py-2"
          />
        </div>

        <div className="flex flex-col">
          <label className="text-sm text-gray-600 mb-1">
            Maksymalna liczba przesiadek
          </label>
          <input
            type="number"
            value={maxStops}
            onChange={(e) => setMaxStops(Number(e.target.value))}
            min="0"
            max="5"
            className="border rounded-lg px-4 py-2"
          />
        </div>

      </div>
      <button
        onClick={searchFlights}
        disabled={loading}
        className="w-full bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700 disabled:bg-gray-400"
      >
        {loading ? 'Szukam...' : 'Szukaj lotów'}
      </button>

      {error && <div className="mt-4 p-3 bg-red-100 text-red-700 rounded">{error}</div>}

      {results && results.length > 0 && (
        <div className="mt-6">
          <h3 className="text-xl font-semibold mb-3">Znalezione połączenia:</h3>
          {results.map((route, idx) => (
            <div key={idx} className="border-t py-3 first:border-t-0">
              <div className="flex flex-col">
                {(route.airport_names || route.path).map((airport, index) => (
                  <span key={index}>
                    {airport}
                  </span>
                ))}
              </div>
              <div className="text-gray-600">
                Przesiadki: {route.stops} &nbsp;|&nbsp;
                Linie lotnicze: {route.airlines.join(', ')}
              </div>
            </div>
          ))}
        </div>
      )}
      {results && results.length === 0 && !error && (
        <div className="mt-4 text-yellow-700 bg-yellow-50 p-3 rounded">
          Brak połączeń dla tych kryteriów.
        </div>
      )}
    </div>
  );
}
