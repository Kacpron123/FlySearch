import { useState, useEffect } from 'react';

const API_BASE = 'http://localhost:8000';

export default function Statistics() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const res = await fetch(`${API_BASE}/statistics`, { method: 'POST' });
        if (!res.ok) throw new Error('Nie udało się pobrać statystyk');
        const data = await res.json();
        setStats(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  if (loading) return <div className="text-center p-6">Ładowanie statystyk...</div>;
  if (error) return <div className="text-red-600 text-center p-6">{error}</div>;

  return (
    <div className="bg-white rounded-xl shadow p-6">
      <h3 className="text-xl font-semibold mb-4">Baza danych lotniczych</h3>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="Kraje" value={stats?.countries || 0} />
        <StatCard title="Lotniska" value={stats?.airports || 0} />
        <StatCard title="Linie lotnicze" value={stats?.airlines || 0} />
        <StatCard title="Trasy" value={stats?.routes || 0} />
      </div>
    </div>
  );
}

function StatCard({ title, value }) {
  return (
    <div className="bg-gray-50 p-4 rounded-lg text-center">
      <div className="text-2xl font-bold text-blue-600">{value.toLocaleString()}</div>
      <div className="text-gray-600">{title}</div>
    </div>
  );
}
