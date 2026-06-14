import { useEffect } from 'react';
import { MapContainer, TileLayer, Marker, Polyline, Popup, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Naprawa brakujących ikon w Leaflet dla Vite/Webpack
import icon from 'leaflet/dist/images/marker-icon.png';
import iconShadow from 'leaflet/dist/images/marker-shadow.png';

let DefaultIcon = L.icon({
  iconUrl: icon,
  shadowUrl: iconShadow,
  iconAnchor: [12, 41]
});
L.Marker.prototype.options.icon = DefaultIcon;

interface Coordinate {
  lat: number;
  lng: number;
}

interface FlightMapProps {
  coordinates: Coordinate[];
  airportNames: string[];
}

// Komponent pomocniczy do automatycznego centrowania mapy na trasie
const MapBounds = ({ coords }: { coords: Coordinate[] }) => {
  const map = useMap();
  useEffect(() => {
    if (coords.length > 0) {
      const bounds = L.latLngBounds(coords.map(c => [c.lat, c.lng]));
      map.fitBounds(bounds, { padding: [50, 50] });
    }
  }, [coords, map]);
  return null;
};

export default function FlightMap({ coordinates, airportNames }: FlightMapProps) {
  if (!coordinates || coordinates.length === 0) return null;

  const positions: [number, number][] = coordinates.map(c => [c.lat, c.lng]);

  return (
    <div className="h-64 w-full rounded-xl overflow-hidden border border-gray-200 mt-4 shadow-sm z-0 relative">
      <MapContainer
        center={positions[0]}
        zoom={4}
        style={{ height: '100%', width: '100%' }}
        scrollWheelZoom={false}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapBounds coords={coordinates} />

        {positions.map((pos, idx) => (
          <Marker key={idx} position={pos}>
            <Popup>{airportNames[idx] || 'Lotnisko'}</Popup>
          </Marker>
        ))}

        {/* Linia łącząca lotniska z zaokrągleniami (geodesic line vibe) */}
        <Polyline
          positions={positions}
          pathOptions={{ color: '#3b82f6', weight: 4, dashArray: '10, 10' }}
        />
      </MapContainer>
    </div>
  );
}
