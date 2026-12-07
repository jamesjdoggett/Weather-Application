from time import perf_counter
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from .provider import WeatherError


class RegistrationTests(TestCase):
    def test_email_registration_and_case_insensitive_sign_in(self):
        password = "Mercury-Drift-8500"
        form = {
            "email": "Weather@Example.com",
            "password1": password,
            "password2": password,
        }
        self.assertRedirects(self.client.post("/accounts/signup/", form), "/")
        user = get_user_model().objects.get(email="weather@example.com")
        self.assertTrue(user.check_password(password))
        self.assertTrue(hasattr(user, "preference"))
        self.client.post("/accounts/logout/")
        form["email"] = "WEATHER@example.com"
        self.assertContains(
            self.client.post("/accounts/signup/", form), "already registered"
        )
        self.assertRedirects(
            self.client.post(
                "/accounts/login/",
                {
                    "username": form["email"],
                    "password": password,
                },
            ),
            "/",
        )


class WeatherRequirementsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.point = {"lat": "41.88", "lon": "-87.62"}

    def test_invalid_postal_country_is_rejected(self):
        response = self.client.get("/api/search/", {"kind": "postal", "q": "60601,USA"})
        self.assertEqual(response.status_code, 400)

    @override_settings(OPENWEATHER_UV_ENABLED=True)
    def test_current_metrics_missing_fields_units_and_cached_dashboard(self):
        with patch("weather.provider.OpenWeatherClient.request") as request:
            request.side_effect = [
                {
                    "main": {"temp": 68},
                    "clouds": {"all": 0},
                    "sys": {"sunrise": 1800000000},
                },
                {
                    "city": {"timezone": -21600},
                    "list": [{"main": {"temp": 70}, "dt": 1800000000}],
                },
                {"current": {"uvi": 0}},
            ]
            response = self.client.get("/api/weather/", self.point)
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["unit"], "F")
            self.assertEqual(data["current"]["cloudiness"], 0)
            self.assertEqual(data["current"]["uv_index"], 0)
            self.assertEqual(data["current"]["sunrise"], 1800000000)
            self.assertIsNone(data["current"]["sunset"])
            self.assertIsNone(data["current"]["humidity"])
            self.assertIsNone(data["forecast"][0]["precipitation"])
            self.assertEqual(request.call_args_list[0].kwargs["units"], "imperial")
            start = perf_counter()
            self.assertEqual(self.client.get("/api/weather/", self.point).json(), data)
            self.assertLess(perf_counter() - start, 2)
            self.assertEqual(request.call_count, 3)
            self.client.post("/api/preference/", {"unit": "C"})
            request.side_effect = [{"main": {"temp": 20}}, {"city": {}, "list": []}, {}]
            response = self.client.get("/api/weather/", self.point)
            self.assertEqual(response.json()["unit"], "C")
            self.assertEqual(request.call_args_list[3].kwargs["units"], "metric")

    def test_geocoding_cache_and_coordinate_request_validation(self):
        with patch("weather.provider.OpenWeatherClient.request") as request:
            request.return_value = []
            query = {"q": "Springfield"}
            for _ in range(2):
                self.assertEqual(
                    self.client.get("/api/search/", query).json(), {"locations": []}
                )
            self.assertEqual(
                self.client.get("/api/weather/", {"lat": 91, "lon": 0}).status_code, 400
            )
            request.assert_called_once()

    def test_refresh_failure_displays_matching_stale_data(self):
        with patch("weather.provider.OpenWeatherClient.request") as request:
            request.side_effect = [{"main": {"temp": 68}}, {"city": {}, "list": []}]
            self.assertFalse(
                self.client.get("/api/weather/", self.point).json()["stale"]
            )
            request.side_effect = WeatherError("OpenWeather timed out.", 504)
            result = self.client.get(
                "/api/weather/", {**self.point, "refresh": "1"}
            ).json()
            self.assertTrue(result["stale"])
            self.assertEqual(result["current"]["temperature"], 68)
            other = self.client.get("/api/weather/", {**self.point, "lat": 40})
            self.assertEqual(other.status_code, 504)
