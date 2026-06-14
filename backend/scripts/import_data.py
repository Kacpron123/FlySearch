import csv
import urllib.request
import sys
from pathlib import Path

# Add backend to Python path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import get_session, close_connection, test_connection
from app.config import ROOT_DIR

DATA_DIR = ROOT_DIR / "backend" / "data"

# Map file keys to URLs and local paths
files = {
    "airports": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat",
        "path": DATA_DIR / "airports.dat",
    },
    "airlines": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airlines.dat",
        "path": DATA_DIR / "airlines.dat",
    },
    "routes": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/routes.dat",
        "path": DATA_DIR / "routes.dat",
    },
    "planes": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/planes.dat",
        "path": DATA_DIR / "planes.dat",
    },
    "countries": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/countries.dat",
        "path": DATA_DIR / "countries.dat",
    },
}


def download_data():
    """Download all data files from OpenFlights repository"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Fetching data to: {DATA_DIR}")
    for info in files.values():
        print(f"Downloading {info['path'].name}...")
        urllib.request.urlretrieve(info["url"], info["path"])
    print("Data fetched successfully.\n" + "-" * 40)


def import_to_neo4j():
    """Import all downloaded data into Neo4j database"""

    # Test database connection
    if not test_connection():
        print("❌ Cannot proceed - database connection failed!")
        return

    # --- 1. CREATE CONSTRAINTS AND INDICES ---
    print("Creating constraints and indices...")
    with get_session() as session:
        constraints = {
            "Airport": "FOR (a:Airport) REQUIRE a.code IS UNIQUE",
            "Country": "FOR (c:Country) REQUIRE c.name IS UNIQUE",
            "Airline": "FOR (al:Airline) REQUIRE al.id IS UNIQUE",
            "Plane": "FOR (p:Plane) REQUIRE p.iata IS UNIQUE",
            "Route": "FOR (r:Route) REQUIRE r.id IS UNIQUE",
        }
        for label, constraint in constraints.items():
            try:
                session.run(
                    f"CREATE CONSTRAINT unique_{label.lower()} IF NOT EXISTS {constraint}"
                )
            except Exception as e:
                print(f"  ⚠️ Constraint for {label} may already exist: {e}")

        # Create indices for better query performance
        session.run("CREATE INDEX IF NOT EXISTS FOR (c:Country) ON (c.code)")
        session.run("CREATE INDEX IF NOT EXISTS FOR (c:Country) ON (c.iso_code)")
        session.run("CREATE INDEX IF NOT EXISTS FOR (c:Country) ON (c.dafif_code)")
        session.run("CREATE INDEX IF NOT EXISTS FOR (a:Airport) ON (a.code)")
        session.run("CREATE INDEX IF NOT EXISTS FOR (al:Airline) ON (al.id)")
        session.run("CREATE INDEX IF NOT EXISTS FOR (p:Plane) ON (p.iata)")
        print("  ✅ Constraints and indices created")

    # --- 2. IMPORT COUNTRIES ---
    print("Importing Countries...")
    with get_session() as session:
        countries_batch = []
        total_countries = 0
        with open(files["countries"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if row and len(row) >= 2:
                    # Remove quotes if present
                    name = row[0].strip('"')
                    iso_code = row[1] if row[1] and row[1] != "\\N" else ""
                    dafif_code = row[2] if len(row) > 2 and row[2] and row[2] != "\\N" else ""

                    # Primary code: use ISO code, fallback to DAFIF, then first 2 letters
                    code = iso_code if iso_code else dafif_code
                    if not code:
                        code = name[:2].upper()

                    countries_batch.append({
                        "name": name,
                        "code": code,
                        "iso_code": iso_code,
                        "dafif_code": dafif_code
                    })
                    total_countries += 1

                if len(countries_batch) >= 1000:
                    session.run(
                        "UNWIND $batch AS row "
                        "MERGE (c:Country {name: row.name}) "
                        "SET c.code = row.code, "
                        "    c.iso_code = row.iso_code, "
                        "    c.dafif_code = row.dafif_code",
                        batch=countries_batch,
                    )
                    countries_batch = []
            if countries_batch:
                session.run(
                    "UNWIND $batch AS row "
                    "MERGE (c:Country {name: row.name}) "
                    "SET c.code = row.code, "
                    "    c.iso_code = row.iso_code, "
                    "    c.dafif_code = row.dafif_code",
                    batch=countries_batch,
                )
        print(f"  ✅ Imported {total_countries} countries")

    # --- 3. IMPORT AIRPORTS AND LINK TO COUNTRIES ---
    print("Importing Airports and linking to Countries...")
    with get_session() as session:
        airports_batch = []
        total_airports = 0
        skipped_airports = 0
        with open(files["airports"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 8:
                    skipped_airports += 1
                    continue
                iata = row[4]
                # Validate IATA code (3 letters, not null)
                if iata and iata != "\\N" and len(iata) == 3:
                    airports_batch.append(
                        {
                            "name": row[1],
                            "city": row[2],
                            "country": row[3],
                            "code": iata,
                            "lat": float(row[6]),
                            "lng": float(row[7]),
                        }
                    )
                    total_airports += 1
                else:
                    skipped_airports += 1

                if len(airports_batch) >= 500:
                    session.run(
                        "UNWIND $batch AS row "
                        "MATCH (c:Country {name: row.country}) "
                        "MERGE (city:City {name: row.city, country_name: row.country}) "
                        "MERGE (city)-[:IN_COUNTRY]->(c) "
                        "MERGE (a:Airport {code: row.code}) "
                        "SET a.name = row.name, a.lat = row.lat, a.lng = row.lng "
                        "MERGE (a)-[:IN_CITY]->(city) "
                        "MERGE (a)-[:LOCATED_IN]->(c)",
                        batch=airports_batch,
                    )
                    airports_batch = []
            if airports_batch:
                session.run(
                    "UNWIND $batch AS row "
                    "MATCH (c:Country {name: row.country}) "
                    "MERGE (city:City {name: row.city, country_name: row.country}) "
                    "MERGE (city)-[:IN_COUNTRY]->(c) "
                    "MERGE (a:Airport {code: row.code}) "
                    "SET a.name = row.name, a.lat = row.lat, a.lng = row.lng "
                    "MERGE (a)-[:IN_CITY]->(city) "
                    "MERGE (a)-[:LOCATED_IN]->(c)",
                    batch=airports_batch,
                )
        print(f"  ✅ Imported {total_airports} airports (skipped {skipped_airports} invalid entries)")

    # --- 4. IMPORT AIRLINES AND LINK TO COUNTRIES ---
    print("Importing Airlines...")
    with get_session() as session:
        airlines_batch = []
        total_airlines = 0
        skipped_airlines = 0
        with open(files["airlines"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 7 or row[0] == "\\N":
                    skipped_airlines += 1
                    continue
                airlines_batch.append(
                    {
                        "id": int(row[0]),
                        "name": row[1],
                        "alias": row[2] if row[2] != "\\N" else "",
                        "iata": row[3] if (row[3] and row[3] != "\\N") else "",
                        "icao": row[4] if (row[4] and row[4] != "\\N") else "",
                        "callsign": row[5] if row[5] != "\\N" else "",
                        "country": row[6],
                        "active": row[7] == "Y",
                    }
                )
                total_airlines += 1

                if len(airlines_batch) >= 500:
                    session.run(
                        "UNWIND $batch AS row "
                        "MERGE (al:Airline {id: row.id}) "
                        "SET al.name = row.name, al.alias = row.alias, "
                        "    al.iata = row.iata, al.icao = row.icao, "
                        "    al.callsign = row.callsign, al.active = row.active "
                        "WITH row, al "
                        "MATCH (c:Country {name: row.country}) "
                        "MERGE (al)-[:BASED_IN]->(c)",
                        batch=airlines_batch,
                    )
                    airlines_batch = []
            if airlines_batch:
                session.run(
                    "UNWIND $batch AS row "
                    "MERGE (al:Airline {id: row.id}) "
                    "SET al.name = row.name, al.alias = row.alias, "
                    "    al.iata = row.iata, al.icao = row.icao, "
                    "    al.callsign = row.callsign, al.active = row.active "
                    "WITH row, al "
                    "MATCH (c:Country {name: row.country}) "
                    "MERGE (al)-[:BASED_IN]->(c)",
                    batch=airlines_batch,
                )
        print(f"  ✅ Imported {total_airlines} airlines (skipped {skipped_airlines} invalid entries)")

    # --- 5. IMPORT PLANES ---
    print("Importing Planes...")
    with get_session() as session:
        planes_batch = []
        total_planes = 0
        skipped_planes = 0
        with open(files["planes"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 3 or row[2] == "\\N":
                    skipped_planes += 1
                    continue
                planes_batch.append({
                    "name": row[0],
                    "iata": row[1],
                    "icao": row[2]
                })
                total_planes += 1

                if len(planes_batch) >= 500:
                    session.run(
                        "UNWIND $batch AS row "
                        "MERGE (p:Plane {iata: row.iata}) "
                        "SET p.name = row.name, p.icao = row.icao",
                        batch=planes_batch,
                    )
                    planes_batch = []
            if planes_batch:
                session.run(
                    "UNWIND $batch AS row "
                    "MERGE (p:Plane {iata: row.iata}) "
                    "SET p.name = row.name, p.icao = row.icao",
                    batch=planes_batch,
                )
        print(f"  ✅ Imported {total_planes} planes (skipped {skipped_planes} invalid entries)")

    # --- 6. IMPORT ROUTES WITH ROUTE NODES ---
    print("Creating Routes with airlines and planes...")
    with get_session() as session:
        routes_batch = []
        total_routes = 0
        skipped_routes = 0
        with open(files["routes"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 6:
                    skipped_routes += 1
                    continue
                airline_id = row[1]
                source, dest = row[2], row[4]
                # Parse plane codes (space-separated IATA codes)
                plane_codes = (
                    [code for code in row[8].split() if code and code != "\\N"]
                    if len(row) > 8
                    else []
                )

                if len(source) == 3 and len(dest) == 3 and airline_id != "\\N":
                    routes_batch.append(
                        {
                            "airline_id": int(airline_id),
                            "source": source,
                            "dest": dest,
                            "plane_codes": plane_codes,
                            "route_id": f"{airline_id}_{source}_{dest}"  # Unique route ID
                        }
                    )
                    total_routes += 1
                else:
                    skipped_routes += 1

                if len(routes_batch) >= 1000:
                    session.run(
                        "UNWIND $batch AS row "
                        "MATCH (start:Airport {code: row.source}) "
                        "MATCH (end:Airport {code: row.dest}) "
                        "MATCH (al:Airline {id: row.airline_id}) "
                        "CREATE (route:Route {id: row.route_id}) "
                        "SET route.distance_km = point.distance(point({latitude: start.lat, longitude: start.lng}), point({latitude: end.lat, longitude: end.lng})) / 1000.0 "
                        "MERGE (start)-[:DEPARTS_FROM]->(route) "
                        "MERGE (route)-[:ARRIVES_AT]->(end) "
                        "MERGE (start)-[df:DIRECT_FLIGHT_TO]->(end) "
                        "SET df.distance_km = route.distance_km "
                        "MERGE (al)-[:OPERATES]->(route) "
                        "WITH route, row "
                        "UNWIND row.plane_codes AS p_code "
                        "MATCH (p:Plane {iata: p_code}) "
                        "MERGE (p)-[:USED_ON]->(route)",
                        batch=routes_batch,
                    )
                    routes_batch = []
            if routes_batch:
                session.run(
                    "UNWIND $batch AS row "
                    "MATCH (start:Airport {code: row.source}) "
                    "MATCH (end:Airport {code: row.dest}) "
                    "MATCH (al:Airline {id: row.airline_id}) "
                    "CREATE (route:Route {id: row.route_id}) "
                    "SET route.distance_km = point.distance(point({latitude: start.lat, longitude: start.lng}), point({latitude: end.lat, longitude: end.lng})) / 1000.0 "
                    "MERGE (start)-[:DEPARTS_FROM]->(route) "
                    "MERGE (route)-[:ARRIVES_AT]->(end) "
                    "MERGE (start)-[df:DIRECT_FLIGHT_TO]->(end) "
                    "SET df.distance_km = route.distance_km "
                    "MERGE (al)-[:OPERATES]->(route) "
                    "WITH route, row "
                    "UNWIND row.plane_codes AS p_code "
                    "MATCH (p:Plane {iata: p_code}) "
                    "MERGE (p)-[:USED_ON]->(route)",
                    batch=routes_batch,
                )
        print(f"  ✅ Created {total_routes} routes (skipped {skipped_routes} invalid entries)")

# --- 7. CALCULATE PAGERANK (HUB SCORE) ---
    print("Calculating PageRank (Hub Scores)...")
    with get_session() as session:
        try:
            session.run(
                "CALL gds.graph.project('airports_graph', 'Airport', 'DIRECT_FLIGHT_TO')"
            )
            session.run(
                "CALL gds.pageRank.write('airports_graph', { "
                "maxIterations: 20, dampingFactor: 0.85, writeProperty: 'hub_score' "
                "})"
            )
            session.run("CALL gds.graph.drop('airports_graph') YIELD graphName")
            print("  ✅ PageRank calculated successfully!")
        except Exception as e:
            print(f"  ⚠️ Could not calculate PageRank: {e}")
    # --- SUMMARY ---
    print("\n" + "=" * 50)
    print("📊 IMPORT SUMMARY")
    print("=" * 50)
    print(f"  Countries:  {total_countries}")
    print(f"  Airports:   {total_airports}")
    print(f"  Airlines:   {total_airlines}")
    print(f"  Planes:     {total_planes}")
    print(f"  Routes:     {total_routes}")
    print("=" * 50)
    print("\n✨ Data imported successfully!")

    close_connection()


if __name__ == "__main__":
    download_data()
    import_to_neo4j()
