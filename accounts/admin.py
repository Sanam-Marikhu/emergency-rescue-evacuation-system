
from django.contrib import admin
from django.utils.html import format_html
from .models import (
    Profile,
    Incident,
    IncidentStatusHistory,
    IncidentMedia,
    EvacuationCenter,
)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'role',
        'preferred_language',
        'theme',
        'created_at',
    )

    list_filter = (
        'role',
        'preferred_language',
        'theme',
    )

    search_fields = (
        'user__username',
        'user__email',
    )


class IncidentStatusHistoryInline(admin.TabularInline):

    model = IncidentStatusHistory
    extra = 1

    fields = (
        'status',
        'message',
        'updated_by',
        'created_at',
    )

    readonly_fields = ('created_at',)

class IncidentMediaInline(admin.TabularInline):

    model = IncidentMedia
    extra = 0

    fields = (
        'media_preview',
        'file',
        'media_type',
        'upload_id',
        'uploaded_at',
    )

    readonly_fields = (
        'media_preview',
        'upload_id',
        'uploaded_at',
    )

    def media_preview(self, obj):

        if not obj or not obj.file:
            return '-'

        if obj.media_type == 'photo':
            return format_html(
                '<a href="{}" target="_blank">'
                '<img src="{}" style="max-width:180px; max-height:130px; '
                'object-fit:contain; border-radius:6px;">'
                '</a>',
                obj.file.url,
                obj.file.url
            )

        if obj.media_type == 'video':
            return format_html(
                '<video controls preload="metadata" '
                'style="max-width:220px; max-height:150px;">'
                '<source src="{}">'
                '</video>',
                obj.file.url
            )

        return '-'

    media_preview.short_description = 'Preview'

@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'incident_type',
        'display_reporter',
        'severity',
        'priority_level',
        'priority_score',
        'status',
        'location',
        'created_at',
    )

    list_filter = (
        'incident_type',
        'severity',
        'priority_level',
        'status',
        'created_at',
    )

    search_fields = (
        'reporter__username',
        'description',
        'location',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    ordering = ('-created_at',)

    inlines = [IncidentStatusHistoryInline,
    IncidentMediaInline,]

    @admin.display(description='Reporter')
    def display_reporter(self, obj):
        if obj.reporter:
            return obj.reporter.username
        return obj.reporter_name or 'Anonymous'

    def save_model(self, request, obj, form, change):
        obj.calculate_priority()
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)

        history_changed = bool(instances)

        for instance in instances:
            if isinstance(instance, IncidentStatusHistory):
                if not instance.updated_by:
                    instance.updated_by = request.user

                instance.save()

        formset.save_m2m()

        if history_changed:
            latest_update = form.instance.status_history.order_by(
                '-created_at'
            ).first()

            if latest_update:
                form.instance.status = latest_update.status
                form.instance.save(
                    update_fields=['status', 'updated_at']
                )



@admin.register(EvacuationCenter)
class EvacuationCenterAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'address',
        'total_capacity',
        'current_occupancy',
        'available_spaces',
        'status',
        'contact_phone',
    )

    list_filter = (
        'status',
    )

    search_fields = (
        'name',
        'address',
        'contact_person',
        'contact_phone',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    ordering = ('name',)

    fieldsets = (
        ('Center Information', {
            'fields': (
                'name',
                'description',
                'address',
                'latitude',
                'longitude',
            )
        }),

        ('Capacity Information', {
            'fields': (
                'total_capacity',
                'current_occupancy',
            )
        }),

        ('Contact Information', {
            'fields': (
                'contact_person',
                'contact_phone',
            )
        }),

        ('Facilities and Status', {
            'fields': (
                'facilities',
                'status',
            )
        }),

        ('Timestamps', {
            'fields': (
                'created_at',
                'updated_at',
            )
        }),
    )