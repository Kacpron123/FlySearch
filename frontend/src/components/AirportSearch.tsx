import { useState } from 'react';

const API_BASE = 'http://localhost:8000';

export default function AirportSearch() {
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState(10);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const searchAirports = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/airports/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, limit }),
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
      <div className="flex gap-4 mb-6">
        <input
          type="text"
          placeholder="Nazwa miasta, lotniska lub kod (np. Warsaw)"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="flex-1 border rounded-lg px-4 py-2"
        />
        <input
          type="number"
          value={limit}
          onChange={(e) => setLimit(Number(e.target.value))}
          min="1"
          max="50"
          className="w-24 border rounded-lg px-4 py-2"
        />
        <button
          onClick={searchAirports}
          disabled={loading}
          className="bg-blue-600 text-white px-6 rounded-lg hover:bg-blue-700"
        >
          Szukaj
        </button>
      </div>

      {error && <div className="p-3 bg-red-100 text-red-700 rounded">{error}</div>}

      {results.length > 0 && (
        <div className="overflow-x-auto">
          <table className="min-w-full table-auto">
            <thead className="bg-gray-100">
              <tr>
                <th className="px-4 py-2 text-left">Kod</th>
                <th className="px-4 py-2 text-left">Nazwa</th>
                <th className="px-4 py-2 text-left">Miasto</th>
                <th className="px-4 py-2 text-left">Kraj</th>
              </tr>
            </thead>
            <tbody>
              {results.map((airport) => (
                <tr key={airport.code} className="border-t">
                  <td className="px-4 py-2 font-mono">{airport.code}</td>
                  <td className="px-4 py-2">{airport.name}</td>
                  <td className="px-4 py-2">{airport.city || '-'}</td>
                  <td className="px-4 py-2">{airport.country || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {results.length === 0 && query && !loading && !error && (
        <div className="text-gray-500 text-center py-4">Brak wyników</div>
      )}
    </div>
  );
}
