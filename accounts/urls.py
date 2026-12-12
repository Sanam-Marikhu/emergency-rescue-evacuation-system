
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path(
    'change-language/',
    views.change_language,
    name='change_language'
    ),

    path('change-theme/', views.change_theme, name='change_theme'),
    path(
        'citizen/dashboard/',
        views.citizen_dashboard,
        name='citizen_dashboard'
    ),

    path(
        'rescue/dashboard/',
        views.rescue_dashboard,
        name='rescue_dashboard'
    ),

        # Evacuation Center Management
    path(
        'rescue/evacuation-centers/',
        views.evacuation_center_list,
        name='evacuation_center_list'
    ),

    path(
        'rescue/evacuation-centers/add/',
        views.evacuation_center_add,
        name='evacuation_center_add'
    ),

    path(
        'rescue/evacuation-centers/<int:center_id>/edit/',
        views.evacuation_center_edit,
        name='evacuation_center_edit'
    ),

    path(
        'rescue/evacuation-centers/<int:center_id>/delete/',
        views.evacuation_center_delete,
        name='evacuation_center_delete'
    ),

    
    path(
        'citizen/report-incident/',
        views.report_incident,
        name='report_incident'
    ),
    path(
        'citizen/sync-offline-report/',
        views.sync_offline_report,
        name='sync_offline_report'
    ),
    path(
    'citizen/incidents/<int:incident_id>/upload-media/',
    views.upload_offline_incident_media,
    name='upload_offline_incident_media'
    ),
    path(
    'citizen/my-reports/',
    views.my_reports,
    name='my_reports'
    ),
    path(
    'citizen/my-reports/<int:incident_id>/',
    views.incident_detail,
    name='incident_detail'
    ),
    path(
    'citizen/notifications/',
    views.notifications,
    name='notifications'
    ),
    path(
    'report-emergency/',
    views.public_report_incident,
    name='public_report_incident'
    ),

    path(
        'report-emergency/submitted/<uuid:reference>/',
        views.public_report_confirmation,
        name='public_report_confirmation'
    ),

    path(
        'track-emergency/',
        views.public_track_incident,
        name='public_track_incident'
    ),
    path(
        'track-emergency/<uuid:reference>/',
        views.public_track_incident,
        name='public_track_incident_detail'
    ),
]
