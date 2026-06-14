# backend/app/config.py
import os
from pathlib import Path

from dotenv import load_dotenv

# config.py jest w backend/app/
# parent to backend/
# parent.parent to katalog główny projektu (flight-graph-project)
ROOT_DIR = Path(__file__).resolve().parent.parent.parent

# Ładujemy .env z samego korzenia monorepo
load_dotenv(ROOT_DIR / ".env")

# Zmienne bazy danych
NEO4J_PORT = os.getenv("NEO4J_PORT", "7687")
NEO4J_USER = os.getenv("NEO4J_USER", "user")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

NEO4J_URI = f"bolt://localhost:{NEO4J_PORT}"
NEO4J_AUTH = (NEO4J_USER, NEO4J_PASSWORD)

OPENSKY_USERNAME=os.getenv("OPENSKY_USERNAME")
OPENSKY_PASSWORD=os.getenv("OPENSKY_USERNAME")
