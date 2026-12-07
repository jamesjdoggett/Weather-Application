# Weather Application screen recording

**Target length:** 4 minutes. Record the screen with the microphone muted.

## Before recording

1. Follow the setup in [README.md](README.md). Confirm the root `.env` contains a valid `OPENWEATHER_API_KEY` and that weather loads. Keep `.env`, terminal history containing secrets, and password-manager prompts off screen.
2. Open PowerShell in the project root and start the server.

   ```powershell
   $env:UV_CACHE_DIR = "$PWD\.uv-cache"
   uv sync --locked
   npm.cmd ci
   npm.cmd run build
   uv run manage.py migrate
   uv run manage.py runserver
   ```

3. Open http://127.0.0.1:8000/ in a signed-out browser window. In a separate session, confirm that **City** search for `Springfield` returns multiple matches and that **ZIP / postal code** search for `60601,US` opens Chicago weather. The exact order of city matches can vary.
4. Open a second PowerShell terminal in the project root. In the editor, queue `config/urls.py`, `weather/provider.py`, `weather/models.py`, and `AGENTS.md`.

## 0:00–0:45 · Create an account and sign in

1. Click **Create account** in the top navigation. Enter `weather-demo-01@example.com` in **Email**. Use a fresh suffix if that account already exists.
2. Enter `Cobalt-Weather-7391!` in **Password** and **Password confirmation**. Use this password only for the demo account. Click **Create account**. The dashboard opens with your email and **Sign out** in the top navigation.
3. Click **Sign out**, then **Sign in**. Enter the same email and password, then click **Sign in** on the form. The signed-in dashboard returns.

## 0:45–1:45 · Disambiguate a city and save it from search

1. Set **Search by** to **City**. In **Location**, enter `Springfield`, then click **Search**. Wait for **Choose a matching location.** and several city buttons labeled with region and country where available.
2. Click **Save** beside **Springfield, Illinois, US**. If Illinois is absent, use another displayed Springfield. That result appears under **Saved locations** before you open its weather.
3. Click the city-name button for the result you saved. The dashboard shows that Springfield's current weather, five-day forecast, and map marker.
4. Set **Temperature** from **°F** to **°C**. Wait for the current temperature and forecast chart to display Celsius.

## 1:45–2:45 · Save from the dashboard and switch locations

1. Set **Search by** to **ZIP / postal code**. Enter `60601,US` in **Location** and click **Search**. The single match opens the Chicago dashboard.
2. In **Current weather**, click **Save location**. Chicago appears under **Saved locations** alongside Springfield.
3. Under **Saved locations**, click the Springfield name and then the Chicago name. Each click updates the location heading, conditions, forecast, and marker. In Chicago, choose a named day from the forecast's **Day** menu to show the chart filtering.
4. Click **Sign out**, then **Sign in** and use the same demo credentials. The dashboard still shows **°C**, and both bookmarks reappear under **Saved locations**.

## 2:45–3:20 · Show the project files

1. Switch to the editor. Open `config/urls.py` and pause with `/api/search/`, `/api/weather/`, and `/api/saved/` visible.
2. Open `weather/provider.py` at `OpenWeatherClient`, then `weather/models.py` at `Preference` and `SavedLocation`.
3. Open `AGENTS.md`. Briefly show **Architecture and stack** and **Implementation and TDD**.

## 3:20–4:00 · Run the automated tests

1. Switch to the second PowerShell terminal and run:

   ```powershell
   $env:UV_CACHE_DIR = "$PWD\.uv-cache"
   uv run --offline --locked manage.py test
   ```

2. Keep `Ran 17 tests` and `OK` visible for a few seconds, then stop recording.

