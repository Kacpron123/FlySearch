# ✈️ FlySearch

FlySearch is a modern Full-Stack application designed for flight connection searching, statistical analysis, and visualizing the world's most important aviation hubs. The project utilizes a **Neo4j** graph database, enabling lightning-fast multi-stop route calculation and advanced airport importance analysis using `hub_score`.

## 🚀 Key Features
* **Flight Search:** Find connections between airports and cities (supports up to 5 stops).
* **Interactive Mapping:** Leaflet-based map visualizing flight paths and the world's top 20 aviation hubs.
* **Database Statistics:** Real-time dashboard showing the number of airports, routes, airlines, and cities in the network.
* **Graph Analysis:** Utilization of the PageRank algorithm (Neo4j GDS) to identify key transit nodes.
* **Historical Data:** Integration with the OpenSky API to retrieve historical flight information.

## 🛠 Tech Stack
* **Backend:** Python, FastAPI, Neo4j, `uv` (dependency management).
* **Frontend:** React, Vite, TypeScript, Tailwind CSS, Leaflet.
* **Database:** Neo4j (Graph Database).
* **Containerization:** Docker & Docker Compose.

## ⚙️ Setup & Running

### 1. Requirements
* Docker and Docker Compose installed.
* Python 3.14+ (for local backend execution).

### 2. Launch the Database
Use Docker Compose to spin up the Neo4j instance:
```bash
docker-compose up -d
```
#### 3. Import Data
Import the OpenFlights dataset into the graph:
```bash
python backend/scripts/import_data.py
```
#### 4. Run Backend API
```bash
cd backend
uv run uvicorn main:app --reload
```
#### 5. Run Frontend
```bash
cd frontend
npm install
npm run dev
```
#### 6. Data Model
The application uses a graph data model where Airports are connected to Cities and Routes.
Edge weights (based on distance_km) allow for complex mathematical routing analysis and centrality calculations.
