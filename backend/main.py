# backend/main.py
from fastapi import FastAPI, HTTPException, Query
from typing import List, Optional, Dict
from pydantic import BaseModel, Field, ConfigDict
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import sys
from pathlib import Path
from unidecode import unidecode
from datetime import datetime, timezone
from opensky_api import OpenSkyApi

sys.path.insert(0, str(Path(__file__).parent))
from app.config import OPENSKY_PASSWORD, OPENSKY_USERNAME
from services.flight_search import FlightSearchService
from utils.country_mapper import CountryMapper
from app.db import test_connection, get_session, close_connection

class HistoricalFlightRequest(BaseModel):
    source: str = Field(..., description="Source airport ICAO code", min_length=2, max_length=4)
    destination: str = Field(..., description="Destination airport ICAO code", min_length=2, max_length=4)
    date: str = Field(..., description="Flight date in YYYY-MM-DD format")
    limit: int = Field(10, description="Maximum number of flights", ge=1, le=100)

class FlightSearchRequest(BaseModel):
    source: str = Field(..., description="Source airport IATA code or City", min_length=2)
    destination: str = Field(..., description="Destination airport IATA code or City", min_length=2)
    max_stops: int = Field(2, description="Maximum number of stops", ge=0, le=5)

class DirectFlightRequest(BaseModel):
    source: str = Field(..., description="Source airport IATA code or City", min_length=2)
    destination: str = Field(..., description="Destination airport IATA code or City", min_length=2)

class AirportSearchRequest(BaseModel):
    query: str = Field(..., description="Search query (airport code, name, or city)")
    limit: int = Field(10, description="Maximum number of results", ge=1, le=50)

class AirportConnectionsRequest(BaseModel):
    airport_code: str = Field(..., description="Airport IATA code", min_length=3, max_length=3)
    limit: int = Field(20, description="Maximum number of destinations", ge=1, le=100)

class AirportInfo(BaseModel):
    code: str
    name: str
    city: Optional[str] = None
    country: Optional[str] = None
    country_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    hub_score: Optional[float] = 0.0
    model_config = ConfigDict(populate_by_name=True)

class FlightPathResponse(BaseModel):
    path: List[str]
    airport_names: List[str] = Field(default_factory=list)
    from_airport: str = Field(alias="from")
    to_airport: str = Field(alias="to")
    coordinates: List[dict] = Field(default_factory=list)
    stops: int
    airlines: List[str]
    total_distance: Optional[float] = None
    model_config = ConfigDict(populate_by_name=True)

class DirectFlightResponse(BaseModel):
    source: str
    destination: str
    airlines: List[str]
    planes: Optional[List[str]] = None
    model_config = ConfigDict(populate_by_name=True)

class AirportConnection(BaseModel):
    destination: str
    airport_name: str
    city: str
    airlines: List[str]
    model_config = ConfigDict(populate_by_name=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_connection()

app = FastAPI(title="Flight Search API", lifespan=lifespan)
flight_service = FlightSearchService()
country_mapper = CountryMapper()

@app.get("/health", tags=["System"])
async def health_check():
    db_connected = test_connection()
    return {"status": "healthy" if db_connected else "unhealthy"}

@app.post("/flights/search", response_model=List[FlightPathResponse], tags=["Flights"])
async def search_flights(request: FlightSearchRequest):
    if not test_connection(): raise HTTPException(status_code=503, detail="DB Error")
    paths = flight_service.find_connections(request.source, request.destination, request.max_stops)
    if not paths: raise HTTPException(status_code=404, detail="No connections found")

    response = []
    for path in paths:
        p = path.to_dict()
        response.append({
            "path": p["path"], "airport_names": p.get("airport_names", []),
            "coordinates": p.get("coordinates", []), "from": p["from"], "to": p["to"],
            "stops": p["stops"], "airlines": p["airlines"], "total_distance": p.get("total_distance")
        })
    return response

@app.post("/airports/search", response_model=List[AirportInfo], tags=["Airports"])
async def search_airports(request: AirportSearchRequest):
    if not test_connection(): raise HTTPException(status_code=503, detail="DB Error")
    normalized_query = unidecode(request.query.lower())
    with get_session() as session:
        result = session.run("""
            MATCH (a:Airport)
            OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:Country)
            OPTIONAL MATCH (a)-[:IN_CITY]->(cityNode:City)
            WITH a, c, cityNode
            WHERE toLower(a.code) CONTAINS $norm_query
               OR toLower(a.name) CONTAINS $norm_query
               OR toLower(a.city) CONTAINS $norm_query
               OR toLower(cityNode.name) CONTAINS $norm_query
               OR toLower(c.name) CONTAINS $norm_query
            RETURN a.code as code,
                   a.name as name,
                   CASE
                       WHEN cityNode.name IS NOT NULL AND cityNode.name <> '\\N' THEN cityNode.name
                       WHEN a.city IS NOT NULL AND a.city <> '\\N' THEN a.city
                       ELSE 'Unknown City'
                   END as city,
                   coalesce(c.name, 'Unknown') as country,
                   coalesce(c.iso_code, 'Unknown') as country_code,
                   a.lat as latitude,
                   a.lng as longitude,
                   coalesce(a.hub_score, 0.0) as hub_score
            ORDER BY
               CASE
                    WHEN toLower(a.code) = $norm_query THEN 1
                    WHEN toLower(cityNode.name) = $norm_query OR toLower(a.city) = $norm_query THEN 2
                    WHEN toLower(a.name) = $norm_query THEN 3
                    WHEN toLower(a.code) STARTS WITH $norm_query THEN 4
                    WHEN toLower(cityNode.name) STARTS WITH $norm_query OR toLower(a.city) STARTS WITH $norm_query THEN 5
                    WHEN toLower(a.name) STARTS WITH $norm_query THEN 6
                    ELSE 7
               END ASC,
               hub_score DESC
            LIMIT $limit
        """, norm_query=normalized_query, limit=request.limit)
        return [dict(record) for record in result]

@app.get("/statistics/hubs", tags=["System"])
async def get_top_hubs():
    if not test_connection(): raise HTTPException(status_code=503, detail="DB Error")
    with get_session() as session:
        # Pobieramy top 20 lotnisk z największym hub_score
        result = session.run("""
            MATCH (a:Airport)
            OPTIONAL MATCH (a)-[:IN_CITY]->(city:City)
            RETURN a.code as code, a.name as name, a.lat as lat, a.lng as lng,
                   coalesce(a.hub_score, 0.0) as hub_score,
                   coalesce(city.name, 'Unknown') as city
            ORDER BY hub_score DESC LIMIT 20
        """)
        return [dict(record) for record in result]

@app.post("/flights/direct", response_model=List[DirectFlightResponse], tags=["Flights"])
async def direct_flights(request: DirectFlightRequest):
    flights = flight_service.find_direct_flights(request.source, request.destination)
    if not flights: raise HTTPException(status_code=404, detail="No direct flights found")
    return flights

@app.post("/flights/shortest", response_model=FlightPathResponse, tags=["Flights"])
async def shortest_path(request: DirectFlightRequest):
    path = flight_service.find_shortest_path(request.source, request.destination)
    if not path: raise HTTPException(status_code=404, detail="No path found")
    p = path.to_dict()
    return {
        "path": p["path"], "airport_names": p.get("airport_names", []),
        "coordinates": p.get("coordinates", []), "from": p["from"], "to": p["to"],
        "stops": p["stops"], "airlines": p["airlines"], "total_distance": p.get("total_distance")
    }

@app.post("/statistics", tags=["System"])
async def get_statistics():
    base_stats = country_mapper.get_country_stats()
    stats = dict(base_stats) if isinstance(base_stats, dict) else (base_stats.model_dump() if hasattr(base_stats, "model_dump") else {})
    with get_session() as session:
        res_airports = session.run("MATCH (a:Airport) RETURN COUNT(a) as c").single()
        if res_airports: stats["airports"] = res_airports["c"]
        res_airlines = session.run("MATCH (al:Airline) RETURN COUNT(al) as c").single()
        if res_airlines: stats["airlines"] = res_airlines["c"]
        res_routes = session.run("MATCH (r:Route) RETURN COUNT(r) as c").single()
        if res_routes: stats["routes"] = res_routes["c"]
        res_cities = session.run("MATCH (c:City) RETURN COUNT(c) as c").single()
        if res_cities: stats["cities"] = res_cities["c"]
    return stats

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, log_level="info")
