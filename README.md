# Weather Application

A Django weather dashboard with SQLite-backed accounts, temperature preferences, and saved locations. Search by city or postal code, use device geolocation, or pick a point on the Leaflet map. The dashboard shows current conditions and a Chart.js forecast with local time, day filtering, precipitation probability, and a data table.

## Setup and startup

Install Python 3.11 or later, uv, and Node.js 22 or later with npm. Run these commands in PowerShell from the project directory.

```powershell
uv sync --locked
npm.cmd ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uv run python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Put the generated secret in `DJANGO_SECRET_KEY` and your OpenWeather API key in `OPENWEATHER_API_KEY` in `.env`. Register and sign in with an email address. Accounts from the earlier username-only build can continue signing in with their original username. If uv cannot access its default cache, set `$env:UV_CACHE_DIR = "$PWD\.uv-cache"` in PowerShell before running uv. On macOS or Linux, use `npm` and `cp` in place of `npm.cmd` and `Copy-Item`.

```powershell
npm.cmd run build
uv run manage.py migrate
uv run manage.py runserver
```

Open http://127.0.0.1:8000/. On a deployed host use HTTPS for device location and set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, and a comma-separated `DJANGO_ALLOWED_HOSTS`. The Django development server serves built assets locally. A deployed setup needs a static files server and `uv run manage.py collectstatic`.

## Checks

```powershell
uv run --offline --locked manage.py test
uv run --offline --locked ruff check .
uv run --offline --locked ruff format --check .
uv run --offline --locked manage.py makemigrations --check --dry-run
node --check weather/static/weather/dashboard.js
```

Tests replace the OpenWeather HTTP transport, so they run offline after dependency installation and require no provider credentials.

## Provider behavior

- [OpenWeather Geocoding](https://openweathermap.org/api/geocoding-api) returns up to five city matches. Postal searches return one match and default to the US. Enter an explicit country such as `SW1A 1AA,GB` for other supported countries.
- [Current Weather](https://openweathermap.org/api/current) and the [Five-Day Forecast](https://openweathermap.org/api/forecast5) use the selected coordinates. Forecast samples are spaced three hours apart. The forecast uses the provider's fixed UTC offset across the window, including dates that can cross a daylight-saving transition.
- OpenWeather calls run on the backend. Geocoding is cached for ten minutes per process. Weather is cached by coordinates and units for five minutes, with labeled fallback data available for up to ten minutes from retrieval. Each provider request uses a ten-second timeout. Live data requires a valid key, network access, and available provider quota. Leaflet loads the basemap from OpenStreetMap.
- UV index is labeled unavailable when the provider omits it. Set `OPENWEATHER_UV_ENABLED=1` only if your key has a [One Call subscription with 3.0 access](https://samples.openweathermap.org/api/one-call-3?collection=one_call_api).
- Accounts persist preferences and saved locations in SQLite. Signed-out visitors keep their temperature unit for the browser session.

## Design source

The implementation follows the 12 functional requirements and five UML diagrams in `Coding_Project_1_Documentation.docx`. Django views act as the controller, the weather service uses an OpenWeather client class and Django's cache, and Django models hold preferences and favorites. The browser uses `/api/search/` and `/api/weather/` for the sequence shown in the diagram. Saved coordinates use fixed-precision decimals for consistent duplicate detection.
