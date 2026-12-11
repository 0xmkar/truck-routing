from django.urls import path

from apps.trips.views import CorridorView, PlacesView, TripView

urlpatterns = [
    path("trips/", TripView.as_view(), name="trip"),
    path("corridors/", CorridorView.as_view(), name="corridor"),
    path("places/", PlacesView.as_view(), name="places"),
]
