# backend/main.py
"""
REST API for flight search using FastAPI.
"""
from fastapi import FastAPI, HTTPException, Query
from typing import List, Optional, Dict
from pydantic import BaseModel, Field, ConfigDict
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import sys
from pathlib import Path
from unidecode import unidecode
# from pyopensky.trino import Trino
from datetime import datetime, timezone
from opensky_api import OpenSkyApi

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from app.config import OPENSKY_PASSWORD, OPENSKY_USERNAME
from services.flight_search import FlightSearchService
from utils.country_mapper import CountryMapper
from app.db import test_connection, get_session, close_connection

class HistoricalFlightRequest(BaseModel):
    """Request model for historical flight search"""
    source: str = Field(..., description="Source airport ICAO code", min_length=2, max_length=4)
    destination: str = Field(..., description="Destination airport ICAO code", min_length=2, max_length=4)
    date: str = Field(..., description="Flight date in YYYY-MM-DD format")
    limit: int = Field(10, description="Maximum number of flights", ge=1, le=100)

# Request/Response Models
class FlightSearchRequest(BaseModel):
    """Request model for flight search"""
    source: str = Field(..., description="Source airport IATA code (e.g., WAW)", min_length=3, max_length=3)
    destination: str = Field(..., description="Destination airport IATA code (e.g., LHR)", min_length=3, max_length=3)
    max_stops: int = Field(2, description="Maximum number of stops", ge=0, le=5)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "source": "WAW",
            "destination": "LHR",
            "max_stops": 2
        }
    })


class DirectFlightRequest(BaseModel):
    """Request model for direct flights"""
    source: str = Field(..., description="Source airport IATA code", min_length=3, max_length=3)
    destination: str = Field(..., description="Destination airport IATA code", min_length=3, max_length=3)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "source": "WAW",
            "destination": "LHR"
        }
    })


class AirportSearchRequest(BaseModel):
    """Request model for airport search"""
    query: str = Field(..., description="Search query (airport code, name, or city)")
    limit: int = Field(10, description="Maximum number of results", ge=1, le=50)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "query": "warsaw",
            "limit": 10
        }
    })


class AirportConnectionsRequest(BaseModel):
    """Request model for airport connections"""
    airport_code: str = Field(..., description="Airport IATA code", min_length=3, max_length=3)
    limit: int = Field(20, description="Maximum number of destinations", ge=1, le=100)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "airport_code": "WAW",
            "limit": 20
        }
    })


# Response Models
class AirportInfo(BaseModel):
    code: str
    name: str
    city: Optional[str] = None
    country: Optional[str] = None
    country_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    model_config = ConfigDict(populate_by_name=True)


class FlightPathResponse(BaseModel):
    path: List[str]
    airport_names: List[str] = Field(default_factory=list)
    from_airport: str = Field(alias="from")
    to_airport: str = Field(alias="to")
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


# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events"""
    print("🚀 Starting Flight Search API...")
    yield
    print("👋 Shutting down Flight Search API...")
    close_connection()


# Initialize FastAPI
app = FastAPI(
    title="Flight Search API",
    description="API for searching flight connections between airports",
    version="1.0.0",
    lifespan=lifespan
)

# Initialize services
flight_service = FlightSearchService()
country_mapper = CountryMapper()


# Health check endpoint (GET - stays as GET for simple checks)
@app.get("/health", tags=["System"])
async def health_check():
    """Check if API and database are working"""
    db_connected = test_connection()
    return {
        "status": "healthy" if db_connected else "unhealthy",
        "database": "connected" if db_connected else "disconnected"
    }

@app.post("/flights/history", response_model=List[Dict], tags=["Flights"])
async def get_historical_flights(request: HistoricalFlightRequest):
    """
    Fetch historical flights that arrived at a given airport on a specific date.
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    # 1. Konwersja daty na timestampy (początek i koniec dnia UTC)
    try:
        start_dt = datetime.strptime(request.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        start_ts = int(start_dt.timestamp())
        # Koniec dnia UTC: start + 86399 sekund
        end_ts = start_ts + 86399
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    # 2. Inicjalizacja API (anonimowa, bez klucza)


    try:
        api = OpenSkyApi()
        flights = api.get_arrivals_by_airport(airport=request.source, begin=start_ts, end=end_ts)
    except Exception as e:
        # Sprawdźmy, czy to błąd związany z brakiem danych historycznych
        error_msg = str(e)
        if "404" in error_msg or "400" in error_msg or "No data" in error_msg:
            raise HTTPException(status_code=404, detail=f"No historical flights available for this airport on the given date. OpenSky API may not provide historical data for anonymous users.")
        else:
            raise HTTPException(status_code=500, detail=f"OpenSky API error: {error_msg}")

    if not flights:
        raise HTTPException(status_code=404, detail="No flights found for this airport on the given date.")
    flights_data = []
    try:
        # 3. Pobranie listy przylotów na dane lotnisko w zadanym przedziale czasowym
        flights = api.get_arrivals_by_airport(
            airport=request.source,
            begin=start_ts,
            end=end_ts
        )

        if flights is None:
            raise HTTPException(status_code=404, detail="No historical flights found for this connection on the given date.")

        # 4. Formatowanie odpowiedzi
        for flight in flights:
            flights_data.append({
                "callsign": flight.callsign,
                "origin": flight.estDepartureAirport,
                "number": flight.number,
                "departure_time": flight.firstSeen,
                "arrival_time": flight.lastSeen,
                "aircraft_code": flight.icao24,
                "airline": flight.airline,
            })
            if len(flights_data) >= request.limit:
                break

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OpenSky API error: {str(e)}")

    return flights_data

# Flight search endpoints (POST with JSON body)
@app.post("/flights/search", response_model=List[FlightPathResponse], tags=["Flights"])
async def search_flights(request: FlightSearchRequest):
    """
    Find flight connections between airports with up to max_stops.

    Send JSON body:
    {
        "source": "WAW",
        "destination": "LHR",
        "max_stops": 2
    }
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    # Validate airports exist
    source_info = flight_service.get_airport_info(request.source)
    dest_info = flight_service.get_airport_info(request.destination)

    if not source_info:
        raise HTTPException(status_code=404, detail=f"Source airport '{request.source}' not found")
    if not dest_info:
        raise HTTPException(status_code=404, detail=f"Destination airport '{request.destination}' not found")

    # Find connections
    paths = flight_service.find_connections(request.source, request.destination, request.max_stops)

    if not paths:
        raise HTTPException(
            status_code=404,
            detail=f"No connections found from {request.source} to {request.destination} with up to {request.max_stops} stops"
        )

    # Convert to response format
    response = []
    for path in paths:
        path_dict = path.to_dict()
        response.append({
            "path": path_dict["path"],
            "airport_names": path_dict.get("airport_names", []),
            "from": path_dict["from"],
            "to": path_dict["to"],
            "stops": path_dict["stops"],
            "airlines": path_dict["airlines"],
            "total_distance": path_dict.get("total_distance")
        })

    return response


@app.post("/flights/direct", response_model=List[DirectFlightResponse], tags=["Flights"])
async def direct_flights(request: DirectFlightRequest):
    """
    Find direct flights between two airports.

    Send JSON body:
    {
        "source": "WAW",
        "destination": "LHR"
    }
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    flights = flight_service.find_direct_flights(request.source, request.destination)

    if not flights:
        raise HTTPException(
            status_code=404,
            detail=f"No direct flights found from {request.source} to {request.destination}"
        )

    return flights


@app.post("/flights/shortest", response_model=FlightPathResponse, tags=["Flights"])
async def shortest_path(request: DirectFlightRequest):
    """
    Find the shortest path (minimum stops) between airports.

    Send JSON body:
    {
        "source": "WAW",
        "destination": "JFK"
    }
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    path = flight_service.find_shortest_path(request.source, request.destination)

    if not path:
        raise HTTPException(
            status_code=404,
            detail=f"No path found from {request.source} to {request.destination}"
        )

    path_dict = path.to_dict()
    return {
        "path": path_dict["path"],
        "from": path_dict["from"],
        "to": path_dict["to"],
        "stops": path_dict["stops"],
        "airlines": path_dict["airlines"],
        "total_distance": path_dict.get("total_distance")
    }


# Airport information endpoints (POST with JSON body)
@app.post("/airports/info", response_model=AirportInfo, tags=["Airports"])
async def get_airport(request: dict):
    """
    Get detailed information about an airport.

    Send JSON body:
    {
        "code": "WAW"
    }
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    code = request.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Missing 'code' field")

    airport = flight_service.get_airport_info(code)

    if not airport:
        raise HTTPException(status_code=404, detail=f"Airport '{code}' not found")

    return airport


@app.post("/airports/connections", response_model=List[AirportConnection], tags=["Airports"])
async def get_airport_connections(request: AirportConnectionsRequest):
    """
    Get all direct destinations from an airport.

    Send JSON body:
    {
        "airport_code": "WAW",
        "limit": 20
    }
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    # Check if airport exists
    airport = flight_service.get_airport_info(request.airport_code)
    if not airport:
        raise HTTPException(status_code=404, detail=f"Airport '{request.airport_code}' not found")

    connections = flight_service.get_airport_connections(request.airport_code, request.limit)

    if not connections:
        raise HTTPException(
            status_code=404,
            detail=f"No direct connections found from airport '{request.airport_code}'"
        )

    return connections


@app.post("/airports/search", response_model=List[AirportInfo], tags=["Airports"])
async def search_airports(request: AirportSearchRequest):
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    normalized_query = unidecode(request.query.lower())

    with get_session() as session:
        result = session.run(
            """
            MATCH (a:Airport)
            OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:Country)
            WHERE toLower(a.code) CONTAINS $norm_query
               OR toLower(a.name) CONTAINS $norm_query
               OR toLower(a.city) CONTAINS $norm_query
               OR toLower(c.name) CONTAINS $norm_query
            RETURN a.code as code,
                   a.name as name,
                   a.city as city,
                   c.name as country,
                   c.iso_code as country_code,
                   a.lat as latitude,
                   a.lng as longitude
            ORDER BY
               CASE WHEN toLower(a.city) = $norm_query THEN 1
                    WHEN toLower(a.name) = $norm_query THEN 2
                    WHEN toLower(a.code) = $norm_query THEN 3
                    ELSE 4 END,
               a.name
            LIMIT $limit
            """,
            norm_query=normalized_query,
            limit=request.limit
        )
        airports = [dict(record) for record in result]

    return airports

# Country endpoints (POST with JSON body)
@app.post("/countries/all", tags=["Countries"])
async def get_all_countries():
    """Get all countries in the database"""
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    countries = country_mapper.get_all_countries()
    return countries


@app.post("/countries/get", tags=["Countries"])
async def get_country(request: dict):
    """
    Get country by ISO or DAFIF code.

    Send JSON body:
    {
        "code": "PL"
    }
    """
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    code = request.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Missing 'code' field")

    country = country_mapper.get_country_by_code(code)

    if not country:
        raise HTTPException(status_code=404, detail=f"Country with code '{code}' not found")

    return country


@app.post("/statistics", tags=["System"])
async def get_statistics():
    """Get database statistics"""
    if not test_connection():
        raise HTTPException(status_code=503, detail="Database connection failed")

    stats = country_mapper.get_country_stats()

    with get_session() as session:
        # Get additional stats
        result = session.run("MATCH (a:Airport) RETURN COUNT(a) as airports")
        record = result.single()
        if record:
            stats["airports"] = record["airports"]

        result = session.run("MATCH (al:Airline) RETURN COUNT(al) as airlines")
        record = result.single()
        if record:
            stats["airlines"] = record["airlines"]

        result = session.run("MATCH (r:Route) RETURN COUNT(r) as routes")
        record = result.single()
        if record:
            stats["routes"] = record["routes"]

    return stats


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # w prod ustaw konkretny adres frontendu
    allow_methods=["*"],
    allow_headers=["*"],
)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
