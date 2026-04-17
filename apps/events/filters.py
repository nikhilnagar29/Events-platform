import django_filters
from django.db.models import Q

from apps.events.models import Event


class EventFilter(django_filters.FilterSet):
    """
    Filters for event search:
    - location: exact match (case-insensitive)
    - language: exact match (case-insensitive)
    - starts_after: events starting after this datetime
    - starts_before: events starting before this datetime
    - q: search in title and description
    """

    location = django_filters.CharFilter(field_name="location", lookup_expr="iexact")
    language = django_filters.CharFilter(field_name="language", lookup_expr="iexact")
    starts_after = django_filters.DateTimeFilter(field_name="starts_at", lookup_expr="gte")
    starts_before = django_filters.DateTimeFilter(field_name="starts_at", lookup_expr="lte")
    q = django_filters.CharFilter(method="search_title_description")

    class Meta:
        model = Event
        fields = ["location", "language", "starts_after", "starts_before", "q"]

    def search_title_description(self, queryset, name, value):
        """Search in both title and description fields."""
        return queryset.filter(
            Q(title__icontains=value) | Q(description__icontains=value)
        )
