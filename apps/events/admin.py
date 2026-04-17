from django.contrib import admin

from apps.events.models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "language", "location", "starts_at", "ends_at", "capacity", "created_by")
    list_filter = ("language", "location", "starts_at")
    search_fields = ("title", "description")
    readonly_fields = ("created_at", "updated_at")
