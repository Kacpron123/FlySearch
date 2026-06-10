"""
Country operations directly in Neo4j database.
Provides mapping and querying capabilities for countries stored in the graph database.

Country node properties:
- name: Full country name (e.g., "Poland")
- code: Primary code (ISO 3166-1 alpha-2, e.g., "PL")
- iso_code: ISO 3166-1 alpha-2 code (e.g., "PL")
- dafif_code: Legacy FIPS/DAFIF code (historical, e.g., "PL")
"""
from typing import Optional, Dict, List
import sys
from pathlib import Path

# Add backend to Python path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import get_session, test_connection, close_connection


class CountryMapper:
    """
    Mapper for country operations in Neo4j.
    Handles CRUD operations and queries for countries using the global database connection.
    """

    def __init__(self):
        """Initialize the mapper. Uses global database connection from app.db."""
        pass

    def get_country_by_code(self, code: str) -> Optional[Dict]:
        """
        Fetch a country by any code (primary, ISO, or DAFIF).

        Args:
            code: Country code to search for (e.g., "PL", "US", "UK", "GM")

        Returns:
            Dictionary with country data or None if not found
            Example: {'name': 'Poland', 'code': 'PL', 'iso_code': 'PL', 'dafif_code': 'PL'}
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) "
                "WHERE c.code = $code OR c.iso_code = $code OR c.dafif_code = $code "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code "
                "LIMIT 1",  # Add LIMIT to ensure single result
                code=code
            )
            record = result.single()
            return dict(record) if record else None

    def get_country_by_name(self, name: str) -> Optional[Dict]:
        """
        Fetch a country by partial name match (case-insensitive).
        Returns the first matching country.

        Args:
            name: Country name or partial name (e.g., "Pol", "United")

        Returns:
            Dictionary with country data or None if not found
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) WHERE c.name CONTAINS $name "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code "
                "LIMIT 1",
                name=name
            )
            record = result.single()
            return dict(record) if record else None

    def get_exact_country_by_name(self, name: str) -> Optional[Dict]:
        """
        Fetch a country by exact name match (case-sensitive).

        Args:
            name: Exact country name (e.g., "Poland", "United States")

        Returns:
            Dictionary with country data or None if not found
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) WHERE c.name = $name "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code",
                name=name
            )
            record = result.single()
            return dict(record) if record else None

    def get_country(self, name: str = None, iso_code: str = None, dafif_code: str = None) -> Optional[Dict]:
        """
        Get an existing country by name or code. Does NOT create new countries.

        Args:
            name: Country name (exact match)
            iso_code: ISO 3166-1 alpha-2 code (e.g., "PL")
            dafif_code: Legacy FIPS/DAFIF code (e.g., "UK")

        Returns:
            Dictionary with country data or None if not found

        Examples:
            country = mapper.get_country(name="Poland")
            country = mapper.get_country(iso_code="PL")
            country = mapper.get_country(dafif_code="UK")
        """
        with get_session() as session:
            # Build query dynamically based on provided parameters
            if name:
                result = session.run(
                    "MATCH (c:Country {name: $name}) "
                    "RETURN c.name as name, c.code as code, "
                    "       c.iso_code as iso_code, c.dafif_code as dafif_code",
                    name=name
                )
            elif iso_code:
                result = session.run(
                    "MATCH (c:Country {iso_code: $iso_code}) "
                    "RETURN c.name as name, c.code as code, "
                    "       c.iso_code as iso_code, c.dafif_code as dafif_code",
                    iso_code=iso_code
                )
            elif dafif_code:
                result = session.run(
                    "MATCH (c:Country {dafif_code: $dafif_code}) "
                    "RETURN c.name as name, c.code as code, "
                    "       c.iso_code as iso_code, c.dafif_code as dafif_code",
                    dafif_code=dafif_code
                )
            else:
                return None

            record = result.single()
            return dict(record) if record else None

    def get_all_countries(self) -> List[Dict]:
        """
        Get all countries from the database, ordered alphabetically by name.

        Returns:
            List of country dictionaries
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code "
                "ORDER BY c.name"
            )
            return [dict(record) for record in result]

    def get_countries_with_airports(self) -> List[Dict]:
        """
        Get countries that have at least one airport, ordered by airport count.

        Returns:
            List of countries with airport counts
            Example: [{'name': 'United States', 'code': 'US', 'airport_count': 1500}, ...]
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country)<-[:LOCATED_IN]-(a:Airport) "
                "RETURN c.name as name, c.code as code, "
                "       COUNT(a) as airport_count "
                "ORDER BY airport_count DESC"
            )
            return [dict(record) for record in result]

    def search_countries(self, query: str) -> List[Dict]:
        """
        Search countries by name or code (partial match, case-insensitive).

        Args:
            query: Search string (e.g., "pol", "uni", "pl")

        Returns:
            List of matching countries (max 50 results)
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) "
                "WHERE c.name CONTAINS $search_value "
                "   OR c.code CONTAINS $search_value "
                "   OR c.iso_code CONTAINS $search_value "
                "   OR c.dafif_code CONTAINS $search_value "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code "
                "ORDER BY c.name "
                "LIMIT 50",
                search_value=query.upper()
            )
            return [dict(record) for record in result]

    def get_country_stats(self) -> Dict:
        """
        Get statistics about countries and their relationships.

        Returns:
            Dictionary with counts of countries, airports, and airlines
            Example: {'total_countries': 243, 'total_airports': 5000, 'total_airlines': 600}
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) "
                "OPTIONAL MATCH (c)<-[:LOCATED_IN]-(a:Airport) "
                "OPTIONAL MATCH (c)<-[:BASED_IN]-(al:Airline) "
                "RETURN COUNT(DISTINCT c) as total_countries, "
                "       COUNT(DISTINCT a) as total_airports, "
                "       COUNT(DISTINCT al) as total_airlines"
            )
            return dict(result.single())

    def get_country_by_iso(self, iso_code: str) -> Optional[Dict]:
        """
        Fetch a country by ISO code specifically.

        Args:
            iso_code: ISO 3166-1 alpha-2 code (e.g., "PL", "US")

        Returns:
            Dictionary with country data or None
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) WHERE c.iso_code = $iso_code "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code",
                iso_code=iso_code
            )
            record = result.single()
            return dict(record) if record else None

    def get_country_by_dafif(self, dafif_code: str) -> Optional[Dict]:
        """
        Fetch a country by DAFIF/FIPS code specifically.

        Args:
            dafif_code: Legacy DAFIF/FIPS code (e.g., "PL", "UK", "GM")

        Returns:
            Dictionary with country data or None
        """
        with get_session() as session:
            result = session.run(
                "MATCH (c:Country) WHERE c.dafif_code = $dafif_code "
                "RETURN c.name as name, c.code as code, "
                "       c.iso_code as iso_code, c.dafif_code as dafif_code",
                dafif_code=dafif_code
            )
            record = result.single()
            return dict(record) if record else None


# ============================================
# USAGE EXAMPLES
# ============================================

if __name__ == "__main__":
    """
    Example usage of the CountryMapper class.
    Run this file directly to test the mapper functionality.
    """
    print("🔍 Testing database connection...")

    # Test database connection
    if test_connection():
        # Initialize the mapper
        mapper = CountryMapper()

        print("\n📊 Country Mapper Tests:")

        # Get all countries
        all_countries = mapper.get_all_countries()
        print(f"\n  Total countries in database: {len(all_countries)}")

        if len(all_countries) == 0:
            print("\n  ⚠️  No countries found in database!")
            print("  Please import data first using:")
            print("  uv run scripts/import_data.py")
        else:
            # Example 1: Get country by code (any code)
            print("\n  [1] Get country by code 'PL':")
            country = mapper.get_country_by_code("PL")
            print(f"      {country}")

            # Example 2: Get country by DAFIF code (different from ISO)
            print("\n  [2] Get country by DAFIF code 'UK' (United Kingdom):")
            country = mapper.get_country_by_code("UK")
            print(f"      {country}")

            # Example 3: Get country by DAFIF code 'GM' (Germany)
            print("\n  [3] Get country by DAFIF code 'GM' (Germany):")
            country = mapper.get_country_by_code("GM")
            print(f"      {country}")

            # Example 4: Get country by name (partial match)
            print("\n  [4] Get country by name 'Poland':")
            country = mapper.get_country_by_name("Poland")
            print(f"      {country}")

            # Example 5: Exact name match
            print("\n  [5] Get exact country by name 'United States':")
            country = mapper.get_exact_country_by_name("United States")
            print(f"      {country}")

            # Example 6: Search countries
            print("\n  [6] Search countries with query 'pol':")
            results = mapper.search_countries("pol")
            print(f"      Found {len(results)} countries")
            for country in results[:3]:
                print(f"        - {country['name']} (ISO: {country['iso_code']}, DAFIF: {country['dafif_code']})")

            # Example 7: Get by ISO code specifically
            print("\n  [7] Get country by ISO code 'DE':")
            country = mapper.get_country_by_iso("DE")
            print(f"      {country}")

            # Example 8: Get by DAFIF code specifically
            print("\n  [8] Get country by DAFIF code 'GM' (Germany):")
            country = mapper.get_country_by_dafif("GM")
            print(f"      {country}")

            # Example 9: Get countries with airports
            print("\n  [9] Top 5 countries with most airports:")
            countries_with_airports = mapper.get_countries_with_airports()
            for i, country in enumerate(countries_with_airports[:5], 1):
                print(f"        {i}. {country['name']}: {country['airport_count']} airports")

            # Example 10: Get country statistics
            print("\n  [10] Database statistics:")
            stats = mapper.get_country_stats()
            print(f"        Countries: {stats['total_countries']}")
            print(f"        Airports: {stats['total_airports']}")
            print(f"        Airlines: {stats['total_airlines']}")

            # Example 11: Get country by ISO code
            print("\n  [11] Get country example:")
            new_country = mapper.get_country(
                iso_code="PL"
            )
            print(f"        retrieved: {new_country}")

            # Example 12: Iterate through first 5 countries
            print("\n  [12] First 5 countries alphabetically:")
            for country in all_countries[:5]:
                print(f"        {country['name']}: "
                      f"ISO={country['iso_code']}, "
                      f"DAFIF={country['dafif_code']}")

        # Close the database connection
        close_connection()
    else:
        print("❌ Cannot proceed - database connection failed!")
