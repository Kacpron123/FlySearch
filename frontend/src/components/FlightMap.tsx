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

const generateGeodesicPath = (start: Coordinate, end: Coordinate) => {
  const lat1 = (start.lat * Math.PI) / 180;
  const lon1 = (start.lng * Math.PI) / 180;
  const lat2 = (end.lat * Math.PI) / 180;
  const lon2 = (end.lng * Math.PI) / 180;

  const d = 2 * Math.asin(Math.sqrt(
    Math.sin((lat1 - lat2) / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin((lon1 - lon2) / 2) ** 2
  ));

  const points = [];
  const segments = 50;
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const A = Math.sin((1 - t) * d) / Math.sin(d);
    const B = Math.sin(t * d) / Math.sin(d);
    const x = A * Math.cos(lat1) * Math.cos(lon1) + B * Math.cos(lat2) * Math.cos(lon2);
    const y = A * Math.cos(lat1) * Math.sin(lon1) + B * Math.cos(lat2) * Math.sin(lon2);
    const z = A * Math.sin(lat1) + B * Math.sin(lat2);

    const lat = Math.atan2(z, Math.sqrt(x ** 2 + y ** 2));
    const lon = Math.atan2(y, x);
    points.push([(lat * 180) / Math.PI, (lon * 180) / Math.PI]);
  }
  return points;
};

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

  // 1. Obliczamy ścieżki łuków
  const polylinePaths = [];
  for (let i = 0; i < coordinates.length - 1; i++) {
    polylinePaths.push(generateGeodesicPath(coordinates[i], coordinates[i + 1]));
  }

  return (
    <div className="h-full w-full rounded-xl overflow-hidden border border-gray-200 mt-4 shadow-sm z-0 relative">
      <MapContainer
        center={[coordinates[0].lat, coordinates[0].lng]} // Poprawione: używamy coordinates
        zoom={4}
        style={{ height: '100%', width: '100%' }}
        scrollWheelZoom={true}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapBounds coords={coordinates} />

        {/* 2. Przywróciłem renderowanie markerów */}
        {coordinates.map((coord, idx) => (
          <Marker key={idx} position={[coord.lat, coord.lng]}>
            <Popup>{airportNames[idx] || 'Lotnisko'}</Popup>
          </Marker>
        ))}

        {/* 3. Renderowanie łuków */}
        {polylinePaths.map((path, idx) => (
          <Polyline
            key={idx}
            positions={path as [number, number][]} // Jawne rzutowanie typu dla pewności
            pathOptions={{ color: '#3b82f6', weight: 4, dashArray: '10, 10' }}
          />
        ))}
      </MapContainer>
    </div>
  );
}
