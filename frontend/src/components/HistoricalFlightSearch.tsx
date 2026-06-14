import { useState } from 'react';

const API_BASE = 'http://localhost:8000';

export default function HistoricalFlightSearch() {
  const [source, setSource] = useState('EPWA'); // kod ICAO dla Warszawy Okęcie
  const [destination, setDestination] = useState('EGLL'); // kod ICAO dla Londyn Heathrow
  const [date, setDate] = useState('');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

  const searchHistoricalFlights = async () => {
    if (!date) return;
    setLoading(true);
    setError(null);
    setResults(null);

    try {
      const response = await fetch(`${API_BASE}/flights/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source, destination, date, limit: 20 }),
      });
      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || 'Błąd wyszukiwania');
      }
      const data = await response.json();
      setResults(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-xl shadow p-6 mt-6">
      <h2 className="text-xl font-semibold mb-4">✈️ Wyszukaj historyczne loty</h2>
      <div className="grid md:grid-cols-3 gap-4 mb-6">

        <div className="flex flex-col">
          <label className="text-sm text-gray-600 mb-1">
            Lotnisko źródłowe (ICAO)
          </label>
          <input
            type="text"
            placeholder="np. EPWA"
            value={source}
            onChange={(e) => setSource(e.target.value.toUpperCase())}
            className="border rounded-lg px-4 py-2"
          />
        </div>

        <div className="flex flex-col">
          <label className="text-sm text-gray-600 mb-1">
            Lotnisko docelowe (ICAO)
          </label>
          <input
            type="text"
            placeholder="np. EGLL"
            value={destination}
            onChange={(e) => setDestination(e.target.value.toUpperCase())}
            className="border rounded-lg px-4 py-2"
          />
        </div>

        <div className="flex flex-col">
          <label className="text-sm text-gray-600 mb-1">
            Data lotu
          </label>
          <input
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
            className="border rounded-lg px-4 py-2"
          />
        </div>

      </div>
      <button
        onClick={searchHistoricalFlights}
        disabled={loading || !date}
        className="w-full bg-green-600 text-white py-2 rounded-lg hover:bg-green-700 disabled:bg-gray-400"
      >
        {loading ? 'Pobieranie danych...' : 'Szukaj historycznych lotów'}
      </button>

      {error && <div className="mt-4 p-3 bg-red-100 text-red-700 rounded">{error}</div>}

      {results && results.length > 0 && (
        <div className="mt-6">
          <h3 className="text-lg font-semibold mb-3">Znalezione loty ({results.length}):</h3>
          <div className="space-y-3">
            {results.map((flight, idx) => (
              <div key={idx} className="border rounded-lg p-3">
                <div className="font-mono font-bold">
                  {flight.callsign || 'Nieznany'} {flight.number || ''}
                </div>
                <div className="grid grid-cols-2 gap-2 text-sm text-gray-600 mt-1">
                  <div>🛫 Odlot: {new Date(flight.departure_time * 1000).toLocaleString()}</div>
                  <div>🛬 Przylot: {new Date(flight.arrival_time * 1000).toLocaleString()}</div>
                </div>
                <div className="text-xs text-gray-500">Samolot: {flight.aircraft_code || 'Brak danych'}</div>
              </div>
            ))}
          </div>
        </div>
      )}
      {results && results.length === 0 && !error && (
        <div className="mt-4 text-yellow-700 bg-yellow-50 p-3 rounded">
          Brak lotów dla tej trasy w wybranym dniu.
        </div>
      )}
    </div>
  );
}
