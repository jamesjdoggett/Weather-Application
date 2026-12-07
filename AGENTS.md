# Weather Application

## Architecture and stack

Use Python, Django, SQLite, uv, Tailwind CSS, DaisyUI, Chart.js, and Leaflet with OpenStreetMap tiles. Use Django templates and session authentication. Keep views thin and put provider requests and caching in the weather service. Store preferences and coordinate-based favorites in Django models and scope favorites to their owner. Maintain the README setup and stack instructions.

## Implementation and TDD

Implement FR-1 through FR-12 in small Red → Green → Refactor slices. Write and run a failing test, implement the minimum behavior, run the tests, and refactor without changing behavior. Keep dependencies and services minimal. Run migrations, Django checks, Ruff, and the full test suite before completion.

## Testing seams and mocking

Isolate OpenWeather requests in a client class and mock that client in automated tests. Cover authentication, unit persistence, search ambiguity, geolocation request handling, weather and forecast parsing, favorites ownership and duplicates, caching, API errors, and timeouts. Verify chart interaction, map controls, and browser permissions manually.

## Security and reliability

Read secrets from the root .env. Keep it out of Git and provide a placeholder .env.example. Route OpenWeather requests through Django, protect credentials, validate inputs, and enforce CSRF and authorization. Apply a 10-second upstream timeout. Cache geocoding and weather for up to 10 minutes and label stale or unavailable data. Use authorized endpoints and document provider-plan prerequisites.

## Deliverables

Maintain accurate requirements and diagrams, README setup, migration, and test instructions. Verify the live application using the user's key before recording the Canvas demonstration and keep the key out of the recording.
