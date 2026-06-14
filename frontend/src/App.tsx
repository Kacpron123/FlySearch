import { useState } from 'react';
import FlightSearch from './components/FlightSearch';
import AirportSearch from './components/AirportSearch';
import Statistics from './components/Statistics';
import HistoricalFlightSearch from './components/HistoricalFlightSearch';
import FlightMap from './components/FlightMap';

interface FlightPath {
  path: string[];
  airport_names: string[];
  coordinates: { lat: number; lng: number }[];
  from: string;
  to: string;
  stops: number;
  airlines: string[];
  total_distance?: number;
}

function App() {
  const [activeTab, setActiveTab] = useState('flights');
  const [selectedFlight, setSelectedFlight] = useState<FlightPath | null>(null);

  return (
    <div className="flex h-screen overflow-hidden bg-gray-100">
      {/* Lewy panel */}
      <div className="w-1/3 h-full overflow-y-auto p-6 border-r border-gray-200 bg-white">
        <h1 className="text-2xl font-bold mb-6 text-center">✈️ FlySearch</h1>

        <div className="flex justify-center gap-2 mb-6 flex-wrap">
          {['flights', 'airports', 'stats', 'history'].map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-3 py-1 text-sm rounded-lg font-medium transition ${
                activeTab === tab ? 'bg-blue-600 text-white' : 'bg-gray-200 hover:bg-gray-300'
              }`}
            >
              {tab.toUpperCase()}
            </button>
          ))}
        </div>

        {activeTab === 'flights' && <FlightSearch onSelectFlight={setSelectedFlight} />}
        {activeTab === 'airports' && <AirportSearch />}
        {activeTab === 'stats' && <Statistics />}
        {activeTab === 'history' && <HistoricalFlightSearch />}
      </div>

      {/* Prawy panel - Mapa */}
      <div className="w-2/3 h-full bg-gray-50 p-4">
        {selectedFlight ? (
          <div className="h-full w-full rounded-2xl overflow-hidden shadow-lg border border-gray-200">
            <FlightMap
              key={selectedFlight.path.join('-')}
              coordinates={selectedFlight.coordinates}
              airportNames={selectedFlight.airport_names}
            />
          </div>
        ) : (
          <div className="flex items-center justify-center h-full text-gray-400 italic">
            Wyszukaj i wybierz trasę, aby zobaczyć ją na mapie
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
