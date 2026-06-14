import { useState } from 'react';
import FlightSearch from './components/FlightSearch';
import AirportSearch from './components/AirportSearch';
import Statistics from './components/Statistics';
import HistoricalFlightSearch from './components/HistoricalFlightSearch';

function App() {
  const [activeTab, setActiveTab] = useState('flights');

  return (
    <div className="min-h-screen bg-gray-100">
      <div className="max-w-4xl mx-auto py-8 px-4">
        <h1 className="text-3xl font-bold text-center mb-6">✈️ Flight Search</h1>

        <div className="flex justify-center gap-4 mb-8">
          {['flights', 'airports', 'stats', 'history'].map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-6 py-2 rounded-lg font-medium transition ${
                activeTab === tab
                  ? 'bg-blue-600 text-white'
                  : 'bg-white text-gray-700 hover:bg-gray-200'
              }`}
            >
              {tab === 'flights' && 'Find flight'}
              {tab === 'airports' && 'Search airport'}
              {tab === 'stats' && 'View statistics'}
              {tab === 'history' && 'View history'}
            </button>
          ))}
        </div>

        {activeTab === 'flights' && <FlightSearch />}
        {activeTab === 'airports' && <AirportSearch />}
        {activeTab === 'stats' && <Statistics />}
        {activeTab === 'history' && <HistoricalFlightSearch />}
      </div>
    </div>
  );
}

export default App;
