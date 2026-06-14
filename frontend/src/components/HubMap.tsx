import { MapContainer, TileLayer, CircleMarker, Popup, useMap } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { useEffect } from 'react';
import L from 'leaflet';

interface Hub {
  code: string;
  name: string;
  lat: number;
  lng: number;
  hub_score: number;
  city: string;
}

export default function HubMap({ hubs }: { hubs: Hub[] }) {
  if (!hubs || hubs.length === 0) return null;

  const getRadius = (score: number) => Math.max(score , 5);

  return (
    <div className="h-full w-full rounded-xl overflow-hidden shadow-inner border border-gray-200">
      <MapContainer center={[20, 0]} zoom={2} style={{ height: '100%', width: '100%' }}>
        <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />

        <MapBounds hubs={hubs} />

        {hubs.map((hub) => (
          <CircleMarker
            key={hub.code}
            center={[hub.lat, hub.lng]}
            radius={getRadius(hub.hub_score)}
            pathOptions={{ color: '#2563eb', fillColor: '#3b82f6', fillOpacity: 0.6 }}
          >
            <Popup>
              <div className="font-bold">{hub.name} ({hub.code})</div>
              <div>Miasto: {hub.city}</div>
              <div>Hub Score: {hub.hub_score.toFixed(2)}</div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}

const MapBounds = ({ hubs }: { hubs: Hub[] }) => {
  const map = useMap();
  useEffect(() => {
    if (hubs.length > 0) {
      const bounds = L.latLngBounds(hubs.map(h => [h.lat, h.lng]));
      map.fitBounds(bounds, { padding: [20, 20] });
    }
  }, [hubs, map]);
  return null;
};
