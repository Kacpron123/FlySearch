# 1. Cel projektu
Stworzenie narzędzia do inteligentnego wyszukiwania połączeń lotniczych oraz wizualizacji danych lotniczych w oparciu o grafową bazę danych, ze szczególnym uwzględnieniem analizy hubów przesiadkowych.

# 2. Kluczowe funkcjonalności
Wyszukiwanie połączeń: - Znajdowanie tras z przesiadkami (do 5 stopni).
Obsługa wyszukiwania po kodach lotnisk (IATA) oraz nazwach miast.

## Wizualizacja:
Interaktywna mapa wyświetlająca wybraną trasę (wielokrotne markery + polylines).
Wizualizacja "top 20 hubów" na mapie (okręgi skalowane na podstawie wagi hub_score).

## Analiza danych:
Obliczanie hub_score (PageRank) dla lotnisk w celu priorytetyzacji wyników wyszukiwania.
Dashboard statystyk bazy (liczba lotnisk, linii, tras).

## Integracje:
- Wykorzystanie danych OpenFlights
- Prosta integracja z OpenSky API dla danych historycznych.
  tutaj muszę jednak przyznać że z racji tego serwisu dane są przestarzałe oraz ubogie,
  sprawia to że mało prawdopodbne jest znalezienie danych o lotniskach i trasach w nowoczesnym modelu grafowym.


# 3. Stack technologiczny
- Baza danych: Neo4j (model grafowy: Airport, City, Route, Airline).
- Backend: FastAPI (Python) – komunikacja z bazą grafową, algorytmy wyszukiwania ścieżek.
- Frontend: React + TypeScript + Tailwind CSS (interfejs typu "split-screen").
- Mapy: Leaflet.js (react-leaflet).
- Infrastruktura: Docker & Docker Compose.

# 4. Architektura danych
- Węzły: Airport, City, Country, Airline.
- Relacje: DEPARTS_FROM, ARRIVES_AT, LOCATED_IN, IN_CITY, OPERATES.

Logika priorytetyzacji: Wykorzystanie hub_score do sortowania wyników wyszukiwania (wyszukiwarka "inteligentna").

# Możliwe rozszerzenia
- integracja z api sprawdzania godzin wylotów
  Jest to rozszerzenie które w projekcie jak ten byłby bardzo przydatny, należy się jednak mierzyć z dostępnością i liczbą żądań oraz przede wszystkim kwestią płatności.
  Tutaj **próbowałem** dodać scrappery umożliwiające dośtep do takowych danych, jednak natura rynku sprawia że scrappery szybko przestał działać (any-boty, wewnętrzene zmiany frontendu/enpointów)
