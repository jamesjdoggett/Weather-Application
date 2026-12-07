import math
from decimal import Decimal

from django.contrib.auth import login
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import provider
from .forms import EmailRegistrationForm
from .models import Preference, SavedLocation


def coordinates(params):
    lat, lon = float(params.get("lat", "")), float(params.get("lon", ""))
    if not (
        math.isfinite(lat)
        and math.isfinite(lon)
        and -90 <= lat <= 90
        and -180 <= lon <= 180
    ):
        raise ValueError
    return round(lat, 5), round(lon, 5)


def selected_unit(request):
    unit = request.session.get("unit", Preference.Unit.FAHRENHEIT)
    if request.user.is_authenticated:
        unit = (
            Preference.objects.filter(user=request.user)
            .values_list("unit", flat=True)
            .first()
            or unit
        )
    return unit


@require_GET
def dashboard(request):
    return render(request, "weather/dashboard.html", {"unit": selected_unit(request)})


@require_http_methods(["GET", "POST"])
def signup(request):
    form = EmailRegistrationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        with transaction.atomic():
            user = form.save()
            if user is not None:
                Preference.objects.create(
                    user=user,
                    unit=request.session.get("unit", Preference.Unit.FAHRENHEIT),
                )
        if user is not None:
            login(request, user)
            return redirect("dashboard")
    return render(request, "registration/signup.html", {"form": form})


@require_GET
def search(request):
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("kind", "city")
    if not query or len(query) > 150 or kind not in {"city", "postal"}:
        return JsonResponse({"error": "Enter a city or postal code."}, status=400)
    try:
        return JsonResponse({"locations": provider.search(query, kind)})
    except provider.WeatherError as error:
        return JsonResponse({"error": str(error)}, status=error.status)
    except (AttributeError, TypeError, KeyError):
        return JsonResponse(
            {"error": "OpenWeather returned invalid location data."}, status=502
        )


@require_GET
def weather(request):
    try:
        lat, lon = coordinates(request.GET)
    except ValueError:
        return JsonResponse(
            {"error": "Enter valid latitude and longitude."}, status=400
        )
    try:
        return JsonResponse(
            provider.weather_at(
                lat,
                lon,
                request.GET.get("name", "")[:150].strip(),
                selected_unit(request),
                refresh=request.GET.get("refresh") == "1",
            )
        )
    except provider.WeatherError as error:
        return JsonResponse({"error": str(error)}, status=error.status)
    except (TypeError, KeyError, IndexError):
        return JsonResponse(
            {"error": "OpenWeather returned invalid weather data."}, status=502
        )


@require_POST
def preference(request):
    unit = request.POST.get("unit")
    if unit not in Preference.Unit.values:
        return JsonResponse({"error": "Choose Celsius or Fahrenheit."}, status=400)
    if request.user.is_authenticated:
        Preference.objects.update_or_create(user=request.user, defaults={"unit": unit})
    request.session["unit"] = unit
    return JsonResponse({"unit": unit})


@require_http_methods(["GET", "POST"])
def saved_locations(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in to save locations."}, status=401)
    locations = SavedLocation.objects.filter(user=request.user)
    if request.method == "POST":
        try:
            lat, lon = coordinates(request.POST)
        except ValueError:
            return JsonResponse(
                {"error": "Enter valid latitude and longitude."}, status=400
            )
        name = request.POST.get("name", "").strip()
        if not name or len(name) > 150:
            return JsonResponse(
                {"error": "Enter a location name of up to 150 characters."}, status=400
            )
        country = request.POST.get("country", "").strip().upper()
        if country and (
            len(country) != 2 or not country.isascii() or not country.isalpha()
        ):
            return JsonResponse(
                {"error": "Enter a two-letter country code."}, status=400
            )
        locations.get_or_create(
            user=request.user,
            latitude=Decimal(str(lat)),
            longitude=Decimal(str(lon)),
            defaults={"name": name, "country": country},
        )
    return JsonResponse(
        {
            "locations": [
                {
                    "id": item.id,
                    "name": item.name,
                    "country": item.country,
                    "lat": float(item.latitude),
                    "lon": float(item.longitude),
                }
                for item in locations
            ]
        }
    )


@require_POST
def remove_location(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in to manage saved locations."}, status=401)
    deleted, _ = SavedLocation.objects.filter(user=request.user, pk=pk).delete()
    if not deleted:
        return JsonResponse({"error": "Saved location not found."}, status=404)
    return JsonResponse({"removed": pk})
