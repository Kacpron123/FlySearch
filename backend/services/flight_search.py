# backend/services/flight_search.py (poprawiona wersja)
"""
Flight search service for finding connections between airports.
"""
import sys
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass
from collections import deque

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import get_session


@dataclass
class FlightPath:
    """Represents a flight path between airports"""
    path: List[str]
    airport_names: List[str]
    airlines: List[str]
    stops: int
    total_distance: Optional[float] = None

    def to_dict(self) -> Dict:
        return {
            "path": self.path,
            "airport_names": self.airport_names,
            "from": self.path[0] if self.path else None,
            "to": self.path[-1] if self.path else None,
            "stops": self.stops,
            "airlines": self.airlines,
            "total_distance": self.total_distance
        }


class FlightSearchService:
    """Service for searching flight connections using Route nodes"""

    def __init__(self):
        self._graph_cache = None
        self._airport_names = self._load_airport_names()

    def _load_airport_names(self):
        """Ładuje mapę kod IATA -> nazwa lotniska"""
        with get_session() as session:
            result = session.run("MATCH (a:Airport) RETURN a.code as code, a.name as name")
            return {record["code"]: record["name"] for record in result}
    def find_direct_flights(self, source: str, dest: str) -> List[Dict]:
        """Find direct flights using Route nodes"""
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
                       collect(DISTINCT al.iata) as airlines,
                       collect(DISTINCT p.iata) as planes
                """,
                source=source.upper(),
                dest=dest.upper()
            )
            return [dict(record) for record in result]

    def get_airport_connections(self, code: str, max_results: int = 20) -> List[Dict]:
        """Get all direct destinations using Route nodes"""
        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport {code: $code})
                MATCH (start)-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end:Airport)
                OPTIONAL MATCH (al:Airline)-[:OPERATES]->(route)
                RETURN end.code as destination,
                       end.name as airport_name,
                       end.city as city,
                       collect(DISTINCT al.iata) as airlines
                ORDER BY end.city
                LIMIT $limit
                """,
                code=code.upper(),
                limit=max_results
            )
            return [dict(record) for record in result]

    def find_connections(self, source: str, dest: str, max_stops: int = 2) -> List[FlightPath]:
        """Find flight connections using Route nodes"""
        source = source.upper()
        dest = dest.upper()

        if source == dest:
            return [FlightPath(path=[source], airport_names=[], airlines=[], stops=0)]

        with get_session() as session:
            # Build graph using Route nodes
            result = session.run(
                """
                MATCH (start:Airport)-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end:Airport)
                OPTIONAL MATCH (al:Airline)-[:OPERATES]->(route)
                RETURN start.code as source,
                       end.code as destination,
                       collect(al.iata) as airlines
                """
            )

            # Build adjacency list with airline info
            graph = {}
            airline_map = {}
            for record in result:
                src = record["source"]
                dst = record["destination"]
                airlines = record["airlines"]

                if src not in graph:
                    graph[src] = []
                    airline_map[src] = {}

                graph[src].append(dst)
                airline_map[src][dst] = airlines[0] if airlines else "Unknown"

            # BFS to find paths
            paths = []
            queue = deque([(source, [source], [], 0)])
            visited_at_depth = {}
            max_paths = 20

            while queue and len(paths) < max_paths:
                current, path, airlines, stops = queue.popleft()

                if current == dest and stops > 0:
                    names = [self._airport_names.get(code, code) for code in path]
                    paths.append(FlightPath(
                        path=path,
                        airport_names=names,   # <--- nowe pole
                        airlines=airlines.copy(),
                        stops=stops - 1
                    ))
                    continue

                if stops > max_stops + 1:
                    continue

                if current in graph:
                    for neighbor in graph[current]:
                        if neighbor in path:
                            continue

                        depth_key = f"{neighbor}_{stops + 1}"
                        if depth_key in visited_at_depth:
                            continue
                        visited_at_depth[depth_key] = True

                        airline = airline_map.get(current, {}).get(neighbor, "Unknown")
                        new_path = path + [neighbor]
                        new_airlines = airlines + [airline]
                        queue.append((neighbor, new_path, new_airlines, stops + 1))

            paths.sort(key=lambda x: x.stops)
            return paths[:20]

    def find_shortest_path(self, source: str, dest: str) -> Optional[FlightPath]:
        """Find shortest path using Neo4j's shortestPath"""
        source = source.upper()
        dest = dest.upper()

        with get_session() as session:
            result = session.run(
                """
                MATCH path = shortestPath(
                    (start:Airport {code: $source})
                    -[:DEPARTS_FROM|ARRIVES_AT*]-
                    (end:Airport {code: $dest})
                )
                WHERE all(node IN nodes(path) WHERE
                    (node:Airport) OR (node:Route))
                RETURN [node in nodes(path) | node.code] as codes,
                       [node in nodes(path) | labels(node)[0]] as types
                """,
                source=source, dest=dest
            )

            record = result.single()
            if record:
                codes = record["codes"]
                types = record["types"]
                # Filter only airport codes
                airports = [codes[i] for i, t in enumerate(types) if t == "Airport"]
                stops = len(airports) - 2 if len(airports) > 2 else 0

                # Get airlines for each segment
                airlines = []
                for i in range(len(airports) - 1):
                    airline = self._get_airline_for_route(airports[i], airports[i+1])
                    airlines.append(airline)

                # Pobierz nazwy lotnisk
                names = [self._airport_names.get(code, code) for code in airports]

                return FlightPath(
                    path=airports,
                    airport_names=names,
                    airlines=airlines,
                    stops=stops
                )
            return None

    def _get_airline_for_route(self, source: str, dest: str) -> str:
        """Get airline for a specific route"""
        with get_session() as session:
            result = session.run(
                """
                MATCH (start:Airport {code: $source})
                MATCH (end:Airport {code: $dest})
                MATCH (start)-[:DEPARTS_FROM]->(route:Route)-[:ARRIVES_AT]->(end)
                MATCH (al:Airline)-[:OPERATES]->(route)
                RETURN al.iata as airline LIMIT 1
                """,
                source=source, dest=dest
            )
            record = result.single()
            return record["airline"] if record else "Unknown"

    def get_airport_info(self, code: str) -> Optional[Dict]:
        """Get airport information"""
        with get_session() as session:
            result = session.run(
                """
                MATCH (a:Airport {code: $code})
                OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:Country)
                RETURN a.code as code,
                       a.name as name,
                       a.city as city,
                       a.lat as latitude,
                       a.lng as longitude,
                       c.name as country,
                       c.code as country_code
                """,
                code=code.upper()
            )
            record = result.single()
            return dict(record) if record else None

    def suggest_airports(self, query: str, limit: int = 5) -> List[Dict]:
        """Suggest airports based on partial match"""
        with get_session() as session:
            result = session.run(
                """
                MATCH (a:Airport)
                WHERE a.code CONTAINS $norm_query
                   OR a.name CONTAINS $norm_query
                   OR a.city CONTAINS $norm_query
                RETURN a.code as code,
                       a.name as name,
                       a.city as city
                LIMIT $limit
                """,
                norm_query=query.upper(),
                limit=limit
            )
            return [dict(record) for record in result]


# Convenience function
def search_flights(source: str, dest: str, max_stops: int = 2) -> List[Dict]:
    service = FlightSearchService()
    paths = service.find_connections(source, dest, max_stops)
    return [p.to_dict() for p in paths]
