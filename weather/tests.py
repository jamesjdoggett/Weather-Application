import io
import json
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from .models import Preference


@override_settings(OPENWEATHER_API_KEY="offline-test-key", OPENWEATHER_UV_ENABLED=False)
class WeatherTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        transport = patch("weather.provider.urlopen")
        self.urlopen = transport.start()
        self.addCleanup(transport.stop)

    def test_ambiguous_city_search(self):
        self.urlopen.return_value = io.BytesIO(
            json.dumps(
                [
                    {
                        "name": "Springfield",
                        "state": "Illinois",
                        "country": "US",
                        "lat": 39.8,
                        "lon": -89.6,
                    },
                    {
                        "name": "Springfield",
                        "state": "Missouri",
                        "country": "US",
                        "lat": 37.2,
                        "lon": -93.3,
                    },
                ]
            ).encode()
        )
        response = self.client.get("/api/search/", {"q": "Springfield"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["name"] for item in response.json()["locations"]],
            [
                "Springfield, Illinois, US",
                "Springfield, Missouri, US",
            ],
        )
        self.assertNotContains(response, "offline-test-key")

    def test_zip_and_country_are_forwarded(self):
        self.urlopen.return_value = io.BytesIO(
            b'{"name":"Chicago","country":"US","lat":41.88,"lon":-87.62}'
        )
        response = self.client.get("/api/search/", {"kind": "postal", "q": "60601,us"})
        self.assertEqual(response.json()["locations"][0]["name"], "Chicago, US")
        url = urlparse(self.urlopen.call_args.args[0])
        self.assertEqual(url.path, "/geo/1.0/zip")
        self.assertEqual(parse_qs(url.query)["zip"], ["60601,US"])

    def test_unknown_zip_returns_no_matches(self):
        self.urlopen.side_effect = HTTPError("url", 404, "not found", {}, None)
        response = self.client.get("/api/search/", {"kind": "postal", "q": "00000"})
        self.assertEqual(response.json(), {"locations": []})

    def test_coordinate_weather_and_forecast_are_normalized_and_cached(self):
        interval = {
            "main": {"temp": 20, "feels_like": 19, "humidity": 54, "pressure": 1016},
            "dt": 1800000000,
            "weather": [{"description": "clear sky"}],
            "wind": {"speed": 4},
        }
        current = {**interval, "name": "Chicago", "sys": {"country": "US"}}
        forecast = {"city": {"timezone": -21600}, "list": [{**interval, "pop": 0.2}]}
        self.urlopen.side_effect = [
            io.BytesIO(json.dumps(item).encode()) for item in (current, forecast)
        ]
        response = self.client.get("/api/weather/", {"lat": 41.88, "lon": -87.62})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Chicago, US")
        self.assertEqual(response.json()["current"]["temperature"], 20)
        self.assertEqual(response.json()["forecast"][0]["precipitation"], 0.2)
        self.assertEqual(response.json()["offset"], -21600)
        self.client.get("/api/weather/", {"lat": 41.88, "lon": -87.62})
        self.assertEqual(self.urlopen.call_count, 2)

    def test_invalid_coordinates_do_not_call_provider(self):
        for invalid in ("nan", "91", "inf", ""):
            self.assertEqual(
                self.client.get(
                    "/api/weather/", {"lat": invalid, "lon": 1}
                ).status_code,
                400,
            )
        self.urlopen.assert_not_called()

    def test_provider_failure_does_not_disclose_url(self):
        self.urlopen.side_effect = URLError("appid=offline-test-key")
        response = self.client.get("/api/search/", {"q": "Chicago"})
        self.assertNotContains(response, "offline-test-key", status_code=502)

    def test_timeout_and_rate_limit(self):
        for failure, expected, message in (
            (TimeoutError(), 504, "timed out"),
            (HTTPError("url", 429, "rate limited", {}, None), 429, "rate limit"),
        ):
            self.urlopen.side_effect = failure
            response = self.client.get("/api/search/", {"q": "Chicago"})
            self.assertContains(response, message, status_code=expected)
            self.assertEqual(self.urlopen.call_args.kwargs["timeout"], 10)

    @override_settings(OPENWEATHER_API_KEY="")
    def test_missing_key(self):
        self.assertEqual(
            self.client.get("/api/search/", {"q": "Chicago"}).status_code, 503
        )
        self.urlopen.assert_not_called()


class AccountTests(TestCase):
    password = "Mercury-Drift-8500"

    def test_signup_logout_login_and_preference(self):
        self.client.post("/api/preference/", {"unit": "C"})
        signup = self.client.post(
            "/accounts/signup/",
            {
                "email": "sam@example.com",
                "password1": self.password,
                "password2": self.password,
            },
        )
        self.assertRedirects(signup, "/")
        self.assertEqual(
            Preference.objects.get(user__username="sam@example.com").unit, "C"
        )
        self.assertEqual(
            self.client.post("/api/preference/", {"unit": "F"}).json(), {"unit": "F"}
        )
        self.assertRedirects(self.client.post("/accounts/logout/"), "/")
        self.assertIn("Sign in", self.client.get("/").content.decode())
        fresh_client = Client()
        self.assertRedirects(
            fresh_client.post(
                "/accounts/login/",
                {
                    "username": "sam@example.com",
                    "password": self.password,
                },
            ),
            "/",
        )
        self.assertContains(
            fresh_client.get("/"), '<option value="F" selected>°F</option>', html=True
        )
        self.assertEqual(
            Preference.objects.get(user__username="sam@example.com").unit, "F"
        )

    def test_saved_locations_are_unique_and_private(self):
        saved = "/api/saved/"
        data = {"lat": "41.88", "lon": "-87.62", "name": "Chicago"}
        self.assertEqual(self.client.post(saved, data).status_code, 401)
        users = get_user_model().objects
        first = users.create_user("first")
        second = users.create_user("second")
        self.client.force_login(first)
        first_save = self.client.post(saved, data).json()["locations"]
        second_save = self.client.post(saved, data).json()["locations"]
        self.assertEqual(first_save, second_save)
        self.assertEqual(len(first_save), 1)
        remove = f"{saved}{first_save[0]['id']}/remove/"
        self.client.force_login(second)
        self.assertEqual(self.client.get(saved).json(), {"locations": []})
        self.assertEqual(self.client.post(remove).status_code, 404)
        self.client.force_login(first)
        self.assertEqual(self.client.post(remove).status_code, 200)
        self.assertEqual(self.client.get(saved).json(), {"locations": []})

    def test_mutations_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(
            client.post("/api/preference/", {"unit": "C"}).status_code, 403
        )


class MapTests(TestCase):
    def test_dashboard_allows_origin_referrer_for_map_tiles(self):
        response = self.client.get("/")
        self.assertEqual(
            response.headers["Referrer-Policy"], "strict-origin-when-cross-origin"
        )
