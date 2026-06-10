"""
Moduł do zarządzania połączeniem z Neo4j.
Centralny punkt dostępu do bazy danych.
"""
from neo4j import GraphDatabase
from typing import Optional
from app.config import NEO4J_URI, NEO4J_AUTH

class Neo4jDriver:
    """Singleton do zarządzania driverem Neo4j"""

    _instance = None
    _driver = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._driver is None:
            self._init_driver()

    def _init_driver(self):
        """Inicjalizuje połączenie z Neo4j"""
        try:
            self._driver = GraphDatabase.driver(
                NEO4J_URI,
                auth=NEO4J_AUTH
            )
            # Test połączenia
            with self._driver.session() as session:
                session.run("RETURN 1")
            print(f"✅ Connected to Neo4j at {NEO4J_URI}")
        except Exception as e:
            print(f"❌ Failed to connect to Neo4j: {e}")
            raise

    @property
    def driver(self):
        """Zwraca driver Neo4j"""
        if self._driver is None:
            self._init_driver()
        return self._driver

    def get_session(self):
        """Zwraca nową sesję"""
        return self.driver.session()

    def close(self):
        """Zamyka połączenie"""
        if self._driver:
            self._driver.close()
            self._driver = None
            print("🔒 Neo4j connection closed")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Globalna instancja
db = Neo4jDriver()


# Funkcje pomocnicze
def get_driver():
    """Zwraca globalny driver Neo4j"""
    return db.driver


def get_session():
    """Zwraca nową sesję"""
    return db.get_session()


def close_connection():
    """Zamyka globalne połączenie"""
    db.close()


def test_connection() -> bool:
    """Testuje połączenie z bazą"""
    try:
        with get_session() as session:
            result = session.run("RETURN datetime() as now")
            record = result.single()
            print(f"✅ Connection successful! Server time: {record['now']}")
            return True
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False


# Przykład użycia
if __name__ == "__main__":
    # Test połączenia
    if test_connection():
        with get_session() as session:
            # Proste zapytanie
            result = session.run("MATCH (n) RETURN count(n) as count")
            count = result.single()["count"]
            print(f"Total nodes in database: {count}")

    close_connection()
