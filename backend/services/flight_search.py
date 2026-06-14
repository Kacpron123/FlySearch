# backend/services/flight_search.py
import sys
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass
from collections import deque

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import get_session

@dataclass
class FlightPath:
    path: List[str]
    airport_names: List[str]
    coordinates: List[Dict[str, float]]
    airlines: List[str]
    stops: int
    total_distance: Optional[float] = None

    def to_dict(self) -> Dict:
        return {
            "path": self.path,
            "airport_names": self.airport_names,
            "coordinates": self.coordinates,
            "from": self.path[0] if self.path else None,
            "to": self.path[-1] if self.path else None,
            "stops": self.stops,
            "airlines": self.airlines,
            "total_distance": round(self.total_distance, 2) if self.total_distance else None
        }

class FlightSearchService:
    def __init__(self):
        self._graph_cache = None
        self._airport_data = self._load_airport_data()

    def _load_airport_data(self):
        with get_session() as session:
            result = session.run("""
                MATCH (a:Airport)
                OPTIONAL MATCH (a)-[:IN_CITY]->(city:City)
                RETURN a.code as code,
                       a.name as name,
                       a.lat as lat,
                       a.lng as lng,
                       coalesce(city.name, 'Unknown') as city
            """)
            data = {}
            for record in result:
                city = record["city"]
                if city == 'Unknown':
                    city = record["name"].split(',')[0]

                data[record["code"]] = {
                    "name": record["name"],
                    "city": city,
                    "lat": record["lat"],
                    "lng": record["lng"]
                }
            return data

    def _resolve_airports(self, query: str) -> List[str]:
        query = query.upper().strip()
        with get_session() as session:
            result = session.run("""
                MATCH (a:Airport)
                OPTIONAL MATCH (a)-[:IN_CITY]->(city:City)
                WITH a, city
                WHERE a.code = $q
                   OR toUpper(a.name) CONTAINS $q
                   OR toUpper(city.name) CONTAINS $q
                RETURN a.code as code
            """, q=query)
            return [record["code"] for record in result]

    def find_direct_flights(self, source: str, dest: str) -> List[Dict]:
        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport {code: $source})
                MATCH (end:Airport {code: $dest})
                MATCH (start)-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end)
                OPTIONAL MATCH (al:Airline)-[:OPERATES]->(route)
                OPTIONAL MATCH (p:Plane)-[:USED_ON]->(route)
                RETURN $source as source,
                       $dest as destination,
                       route.distance_km as distance,
                       collect(DISTINCT al.iata) as airlines,
                       collect(DISTINCT p.iata) as planes
                """,
                source=source.upper(), dest=dest.upper()
            )
            return [dict(record) for record in result]

    def get_airport_connections(self, code: str, max_results: int = 20) -> List[Dict]:
        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport {code: $code})
                MATCH (start)-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end:Airport)
                OPTIONAL MATCH (end)-[:IN_CITY]->(city:City)
                OPTIONAL MATCH (al:Airline)-[:OPERATES]->(route)
                RETURN end.code as destination,
                       end.name as airport_name,
                       coalesce(city.name, 'Unknown') as city,
                       route.distance_km as distance,
                       collect(DISTINCT al.iata) as airlines
                ORDER BY city.name
                LIMIT $limit
                """,
                code=code.upper(), limit=max_results
            )
            return [dict(record) for record in result]

    def find_connections(self, source_query: str, dest_query: str, max_stops: int = 2) -> List[FlightPath]:
        sources = self._resolve_airports(source_query)
        destinations = set(self._resolve_airports(dest_query))

        if not sources or not destinations:
            return []

        if set(sources) & destinations:
            shared_code = list(set(sources) & destinations)[0]
            names = [self._airport_data.get(shared_code, {}).get("city", shared_code)]
            coords = [{"lat": self._airport_data.get(shared_code, {}).get("lat", 0.0),
                       "lng": self._airport_data.get(shared_code, {}).get("lng", 0.0)}]
            return [FlightPath(path=[shared_code], airport_names=names, coordinates=coords, airlines=[], stops=0, total_distance=0.0)]

        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport)-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end:Airport)
                OPTIONAL MATCH (al:Airline)-[:OPERATES]->(route)
                RETURN start.code as source,
                       end.code as destination,
                       min(route.distance_km) as distance,
                       collect(al.iata) as airlines
                """
            )

            graph = {}
            airline_map = {}
            for record in result:
                src = record["source"]
                dst = record["destination"]
                airlines = record["airlines"]
                dist = record["distance"] or 0.0

                if src not in graph:
                    graph[src] = []
                    airline_map[src] = {}

                graph[src].append((dst, dist))
                airline_map[src][dst] = airlines[0] if airlines else "Unknown"

            paths = []
            queue = deque()
            for src in sources:
                queue.append((src, [src], [], 0, 0.0))

            visited_at_depth = {}
            max_paths = 20

            while queue and len(paths) < max_paths:
                current, path, airlines, stops, total_dist = queue.popleft()

                if current in destinations and stops > 0:
                    names = [self._airport_data.get(code, {}).get("city", code) for code in path]
                    coords = [{"lat": self._airport_data.get(code, {}).get("lat", 0.0),
                               "lng": self._airport_data.get(code, {}).get("lng", 0.0)} for code in path]
                    paths.append(FlightPath(
                        path=path,
                        airport_names=names,
                        coordinates=coords,
                        airlines=airlines.copy(),
                        stops=stops - 1,
                        total_distance=total_dist
                    ))
                    continue

                if stops > max_stops + 1:
                    continue

                if current in graph:
                    for neighbor, dist in graph[current]:
                        if neighbor in path: continue

                        depth_key = f"{neighbor}_{stops + 1}"
                        if depth_key in visited_at_depth: continue
                        visited_at_depth[depth_key] = True

                        airline = airline_map.get(current, {}).get(neighbor, "Unknown")
                        queue.append((neighbor, path + [neighbor], airlines + [airline], stops + 1, total_dist + dist))

            paths.sort(key=lambda x: (x.stops, x.total_distance))
            return paths[:20]

    def find_shortest_path(self, source_query: str, dest_query: str) -> Optional[FlightPath]:
        sources = self._resolve_airports(source_query)
        destinations = self._resolve_airports(dest_query)

        if not sources or not destinations:
            return None

        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport) WHERE start.code IN $sources
                MATCH (end:Airport) WHERE end.code IN $destinations
                MATCH path = shortestPath((start)-[:DIRECT_FLIGHT_TO*]-(end))
                RETURN [node in nodes(path) | node.code] as airports,
                       reduce(dist = 0.0, rel in relationships(path) | dist + coalesce(rel.distance_km, 0.0)) as total_distance
                ORDER BY length(path) ASC
                LIMIT 1
                """,
                sources=sources, destinations=destinations
            )

            record = result.single()
            if record:
                airports = record["airports"]
                total_distance = record["total_distance"]
                stops = len(airports) - 2 if len(airports) > 2 else 0

                airlines = [self._get_airline_for_route(airports[i], airports[i+1]) for i in range(len(airports) - 1)]
                names = [self._airport_data.get(code, {}).get("city", code) for code in airports]
                coords = [{"lat": self._airport_data.get(code, {}).get("lat", 0.0),
                           "lng": self._airport_data.get(code, {}).get("lng", 0.0)} for code in airports]

                return FlightPath(
                    path=airports, airport_names=names, coordinates=coords,
                    airlines=airlines, stops=stops, total_distance=total_distance
                )
            return None

    def _get_airline_for_route(self, source: str, dest: str) -> str:
        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport {code: $source})-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end:Airport {code: $dest})
                MATCH (al:Airline)-[:OPERATES]->(route)
                RETURN al.iata as airline LIMIT 1
                """,
                source=source, dest=dest
            )
            record = result.single()
            return record["airline"] if record else "Unknown"

    def get_airport_info(self, code: str) -> Optional[Dict]:
        with get_session() as session:
            result = session.run(
                """
                MATCH (a:Airport {code: $code})
                OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:Country)
                OPTIONAL MATCH (a)-[:IN_CITY]->(city:City)
                RETURN a.code as code,
                       a.name as name,
                       coalesce(city.name, 'Unknown') as city,
                       a.lat as latitude,
                       a.lng as longitude,
                       c.name as country,
                       c.code as country_code,
                       coalesce(a.hub_score, 0) as hub_score
                """,
                code=code.upper()
            )
            record = result.single()
            return dict(record) if record else None

    def suggest_airports(self, query: str, limit: int = 5) -> List[Dict]:
        with get_session() as session:
            result = session.run(
                """
                MATCH (a:Airport)
                OPTIONAL MATCH (a)-[:IN_CITY]->(city:City)
                WHERE a.code CONTAINS $norm_query
                   OR toUpper(a.name) CONTAINS $norm_query
                   OR toUpper(city.name) CONTAINS $norm_query
                RETURN a.code as code,
                       a.name as name,
                       coalesce(city.name, 'Unknown') as city,
                       coalesce(a.hub_score, 0) as hub_score
                ORDER BY hub_score DESC
                LIMIT $limit
                """,
                norm_query=query.upper(), limit=limit
            )
            return [dict(record) for record in result]

_service_instance = None
def get_service() -> FlightSearchService:
    global _service_instance
    if _service_instance is None:
        _service_instance = FlightSearchService()
    return _service_instance

def search_flights(source: str, dest: str, max_stops: int = 2) -> List[Dict]:
    service = get_service()
    paths = service.find_connections(source, dest, max_stops)
    return [p.to_dict() for p in paths]
