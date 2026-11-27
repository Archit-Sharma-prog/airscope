from django.urls import path
from . import views

urlpatterns = [
    path("healthz", views.healthz),
    path("", views.landing),
    path("dashboard/", views.dashboard),
    path("api/cities/", views.cities),
    path("api/trend/", views.trend),
    path("api/hourly/", views.hourly_pattern),
    path("api/evaluate/", views.evaluate),
    path("api/categories/", views.categories),
    path("api/seasonality/", views.seasonality),
    path("api/predict/", views.predict),
]
