import csv
import urllib.request

from neo4j import GraphDatabase

from app.config import NEO4J_AUTH, NEO4J_URI, ROOT_DIR

DATA_DIR = ROOT_DIR / "backend" / "data"

# Mapowanie kluczy na adres URL oraz lokalną ścieżkę pliku Path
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
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Fetching data to: {DATA_DIR}")
    for info in files.values():
        print(f"Downloading {info['path'].name}...")
        urllib.request.urlretrieve(info["url"], info["path"])
    print("Data fetched successfully.\n" + "-" * 40)


def import_to_neo4j():
    try:
        driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)
    except Exception as e:
        print(f"Failed to connect to Neo4j: {e}")
        return

    # --- 1. TWORZENIE OGRANICZEŃ I INDEKSÓW ---
    print("Creating constraints and indices...")
    with driver.session() as session:
        constraints = {
            "Airport": "FOR (a:Airport) REQUIRE a.code IS UNIQUE",
            "Country": "FOR (c:Country) REQUIRE c.name IS UNIQUE",
            "Airline": "FOR (al:Airline) REQUIRE al.id IS UNIQUE",
            "Plane": "FOR (p:Plane) REQUIRE p.iata IS UNIQUE",
        }
        for label, constraint in constraints.items():
            session.run(
                f"CREATE CONSTRAINT unique_{label.lower()} IF NOT EXISTS {constraint}"
            )

    # --- 2. IMPORT KRAJÓW ---
    print("Importing Countries...")
    with driver.session() as session:
        countries_batch = []
        with open(files["countries"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if row:
                    countries_batch.append({"name": row[0]})
                if len(countries_batch) >= 1000:
                    session.run(
                        "UNWIND $batch AS row MERGE (c:Country {name: row.name})",
                        batch=countries_batch,
                    )
                    countries_batch = []
            if countries_batch:
                session.run(
                    "UNWIND $batch AS row MERGE (c:Country {name: row.name})",
                    batch=countries_batch,
                )

    # --- 3. IMPORT LOTNISK ---
    print("Importing Airports and linking to Countries...")
    with driver.session() as session:
        airports_batch = []
        with open(files["airports"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 8:
                    continue
                iata = row[4]
                # Sprawdzenie poprawności kodu IATA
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
                if len(airports_batch) >= 500:
                    session.run(
                        "UNWIND $batch AS row "
                        "MERGE (a:Airport {code: row.code}) "
                        "SET a.name = row.name, a.city = row.city, a.lat = row.lat, a.lng = row.lng "
                        "WITH row, a "
                        "MATCH (c:Country {name: row.country}) "
                        "MERGE (a)-[:LOCATED_IN]->(c)",
                        batch=airports_batch,
                    )
                    airports_batch = []
            if airports_batch:
                session.run(
                    "UNWIND $batch AS row "
                    "MERGE (a:Airport {code: row.code}) "
                    "SET a.name = row.name, a.city = row.city, a.lat = row.lat, a.lng = row.lng "
                    "WITH row, a "
                    "MATCH (c:Country {name: row.country}) "
                    "MERGE (a)-[:LOCATED_IN]->(c)",
                    batch=airports_batch,
                )

    # --- 4. IMPORT LINII LOTNICZYCH ---
    print("Importing Airlines...")
    with driver.session() as session:
        airlines_batch = []
        with open(files["airlines"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 7 or row[0] == "\\N":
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
                if len(airlines_batch) >= 500:
                    session.run(
                        "UNWIND $batch AS row "
                        "MERGE (al:Airline {id: row.id}) "
                        "SET al.name = row.name, al.alias = row.alias, al.iata = row.iata, "
                        "    al.icao = row.icao, al.callsign = row.callsign, al.active = row.active "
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
                    "SET al.name = row.name, al.alias = row.alias, al.iata = row.iata, "
                    "    al.icao = row.icao, al.callsign = row.callsign, al.active = row.active "
                    "WITH row, al "
                    "MATCH (c:Country {name: row.country}) "
                    "MERGE (al)-[:BASED_IN]->(c)",
                    batch=airlines_batch,
                )

    # --- 5. IMPORT SAMOLOTÓW ---
    print("Importing Planes...")
    with driver.session() as session:
        planes_batch = []
        with open(files["planes"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 3 or row[2] == "\\N":
                    continue
                planes_batch.append({"name": row[0], "iata": row[1], "icao": row[2]})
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

    # --- 6. IMPORT TRAS - Z WĘZŁEM ROUTE ---
    print("Creating Routes with airlines and planes...")
    with driver.session() as session:
        routes_batch = []
        with open(files["routes"]["path"], "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 6:
                    continue
                airline_id = row[1]
                source, dest = row[2], row[4]
                # Samoloty w pliku routes są często wymienione po kodach IATA oddzielonych spacją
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
                            "route_id": f"{airline_id}_{source}_{dest}"  # unikalne ID dla trasy
                        }
                    )
                if len(routes_batch) >= 1000:
                    session.run(
                        "UNWIND $batch AS row "
                        "MATCH (start:Airport {code: row.source}) "
                        "MATCH (end:Airport {code: row.dest}) "
                        "MATCH (al:Airline {id: row.airline_id}) "
                        "CREATE (route:Route {id: row.route_id}) "
                        "MERGE (start)-[:DEPARTS_FROM]->(route) "
                        "MERGE (route)-[:ARRIVES_AT]->(end) "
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
                    "MERGE (start)-[:DEPARTS_FROM]->(route) "
                    "MERGE (route)-[:ARRIVES_AT]->(end) "
                    "MERGE (al)-[:OPERATES]->(route) "
                    "WITH route, row "
                    "UNWIND row.plane_codes AS p_code "
                    "MATCH (p:Plane {iata: p_code}) "
                    "MERGE (p)-[:USED_ON]->(route)",
                    batch=routes_batch,
                )

    print("\nData imported successfully.")
    driver.close()


if __name__ == "__main__":
    download_data()
    import_to_neo4j()
