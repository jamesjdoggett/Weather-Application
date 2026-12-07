from django.contrib.auth import views as auth
from django.urls import path

from weather import views
from weather.forms import EmailAuthenticationForm

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("accounts/signup/", views.signup, name="signup"),
    path(
        "accounts/login/",
        auth.LoginView.as_view(authentication_form=EmailAuthenticationForm),
        name="login",
    ),
    path("accounts/logout/", auth.LogoutView.as_view(), name="logout"),
    path("api/search/", views.search),
    path("api/weather/", views.weather),
    path("api/preference/", views.preference),
    path("api/saved/", views.saved_locations),
    path("api/saved/<int:pk>/remove/", views.remove_location),
]
