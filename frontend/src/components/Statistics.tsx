import { useState, useEffect } from 'react';

const API_BASE = 'http://localhost:8000';

export default function Statistics({ onShowHubs }: { onShowHubs: (hubs: any[]) => void }) {
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_BASE}/statistics`, { method: 'POST' })
      .then(res => res.json())
      .then(data => setStats(data))
      .finally(() => setLoading(false));
  }, []);

  const showHubs = async () => {
    const res = await fetch(`${API_BASE}/statistics/hubs`);
    const data = await res.json();
    onShowHubs(data);
  };

  if (loading) return <div>Loading...</div>;

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl shadow p-6">
        <h3 className="text-xl font-semibold mb-4">Database statistics</h3>
        <div className="grid grid-cols-2 gap-3">
          <StatCard title="Airports" value={stats?.airports || 0} />
          <StatCard title="Airlines" value={stats?.airlines || 0} />
          <StatCard title="Routes" value={stats?.routes || 0} />
          <StatCard title="Cities" value={stats?.cities || 0} />
        </div>

        <button
          onClick={showHubs}
          className="mt-6 w-full bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700 transition"
        >
          Show top 20 hubs
        </button>
      </div>
    </div>
  );
}

function StatCard({ title, value }: { title: string, value: number }) {
  return (
    <div className="bg-gray-50 p-4 rounded-lg text-center">
      <div className="text-xl font-bold text-blue-60">{value.toLocaleString()}</div>
      <div className="text-gray-500 text-xs uppercase">{title}</div>
    </div>
  );
}
