import uuid
from django.db import models
from django.contrib.auth.models import User

class Profile(models.Model):

    ROLE_CHOICES = [
        ('citizen', 'Citizen'),
        ('rescue', 'Rescue Team'),
    ]

    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('ne', 'Nepali'),
    ]

    THEME_CHOICES = [
        ('light', 'Light'),
        ('dark', 'Dark'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='citizen'
    )

    preferred_language = models.CharField(
        max_length=2,
        choices=LANGUAGE_CHOICES,
        default='en'
    )

    theme = models.CharField(
        max_length=5,
        choices=THEME_CHOICES,
        default='light'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"


class Incident(models.Model):

    INCIDENT_TYPES = [
        ('flood', 'Flood'),
        ('fire', 'Fire'),
        ('landslide', 'Landslide'),
        ('earthquake', 'Earthquake'),
        ('road_accident', 'Road Accident'),
        ('building_collapse', 'Building Collapse'),
        ('other', 'Other'),
    ]

    SEVERITY_LEVELS = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('under_review', 'Under Review'),
        ('assigned', 'Rescue Team Assigned'),
        ('resolved', 'Resolved'),
        ('rejected', 'Rejected'),
    ]
    priority_score = models.PositiveIntegerField(default=0)

    PRIORITY_CHOICES = [
        ('low', 'Low Priority'),
        ('medium', 'Medium Priority'),
        ('high', 'High Priority'),
        ('critical', 'Critical Priority'),
    ]

    priority_level = models.CharField(
       max_length=10,
       choices=PRIORITY_CHOICES,
       default='medium'
    )

    reporter = models.ForeignKey(
    User,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='reported_incidents'
    )

    reporter_name = models.CharField(
        max_length=100,
        blank=True
    )

    reporter_phone = models.CharField(
        max_length=20,
        blank=True
    )

    public_reference = models.UUIDField(
    null=True,
    blank=True,
    unique=True,
    editable=False
)
    submission_id = models.UUIDField(
    default=None,
    null=True,
    blank=True,
    unique=True,
    editable=False)

    incident_type = models.CharField(
        max_length=30,
        choices=INCIDENT_TYPES
    )

    description = models.TextField()

    severity = models.CharField(
        max_length=10,
        choices=SEVERITY_LEVELS,
        default='medium'
    )
    people_affected = models.PositiveIntegerField(
    default=1,
    help_text="Estimated number of people affected by this incident."
    )

    people_trapped = models.PositiveIntegerField(
    default=0,
    help_text="Estimated number of people trapped and requiring rescue."
    )

    people_injured = models.PositiveIntegerField(
    default=0,
    help_text="Estimated number of injured people."
    )

    location = models.CharField(max_length=255)

    latitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True
    )

    longitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def calculate_priority(self):

     # 1. Severity score
     severity_scores = {
        'low': 10,
        'medium': 25,
        'high': 45,
        'critical': 60,
     }

     score = severity_scores.get(self.severity, 10)

     # 2. Number of people affected
     if self.people_affected <= 5:
        score += 5
     elif self.people_affected <= 20:
        score += 10
     elif self.people_affected <= 50:
        score += 15
     else:
        score += 20

     # 3. Number of injured people
     score += min(self.people_injured * 5, 25)

     # 4. Number of trapped people
     score += min(self.people_trapped * 10, 40)

     # 5. Determine priority level
     if score >= 75:
        priority = 'critical'
     elif score >= 50:
        priority = 'high'
     elif score >= 25:
        priority = 'medium'
     else:
        priority = 'low'

     self.priority_score = score
     self.priority_level = priority

     return score


    def __str__(self):
     reporter_name = (
        self.reporter.username
        if self.reporter
        else self.reporter_name or "Anonymous"
    )

     return f"{self.get_incident_type_display()} - {reporter_name}"
class IncidentStatusHistory(models.Model):

    incident = models.ForeignKey(
        Incident,
        on_delete=models.CASCADE,
        related_name='status_history'
    )

    status = models.CharField(
        max_length=20,
        choices=Incident.STATUS_CHOICES
    )

    message = models.TextField(
        blank=True,
        help_text="Optional message about this status update."
    )

    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='incident_status_updates'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Incident #{self.incident.id} - {self.get_status_display()}"
class IncidentMedia(models.Model):
    MEDIA_TYPES = [
        ('photo', 'Photo'),
        ('video', 'Video'),
    ]

    incident = models.ForeignKey(
        Incident,
        on_delete=models.CASCADE,
        related_name='media'
    )

    upload_id = models.UUIDField(
    default=uuid.uuid4,
    unique=True,
    editable=False
    )

    file = models.FileField(
        upload_to='incident_media/%Y/%m/'
    )

    media_type = models.CharField(
        max_length=10,
        choices=MEDIA_TYPES
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Incident #{self.incident.id} - {self.get_media_type_display()}"





class EvacuationCenter(models.Model):

    STATUS_CHOICES = [
        ('open', 'Open'),
        ('closed', 'Closed'),
        ('maintenance', 'Under Maintenance'),
    ]

    name = models.CharField(
        max_length=150,
        unique=True,
        verbose_name='Center Name'
    )

    description = models.TextField(
        blank=True
    )

    address = models.CharField(
        max_length=255
    )

    latitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True
    )

    longitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True
    )

    total_capacity = models.PositiveIntegerField(
        help_text='Maximum number of people this center can accommodate.'
    )

    current_occupancy = models.PositiveIntegerField(
        default=0,
        help_text='Number of people currently staying at this center.'
    )

    contact_person = models.CharField(
        max_length=100,
        blank=True
    )

    contact_phone = models.CharField(
        max_length=20,
        blank=True
    )

    facilities = models.TextField(
        blank=True,
        help_text='List available facilities, such as food, water, toilets and medical support.'
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='open'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'Evacuation Center'
        verbose_name_plural = 'Evacuation Centers'

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        if self.total_capacity is not None and self.total_capacity < 1:
            raise ValidationError({
                'total_capacity': 'Total capacity must be at least 1.'
            })

        if (
            self.total_capacity is not None
            and self.current_occupancy is not None
            and self.current_occupancy > self.total_capacity
        ):
            raise ValidationError({
                'current_occupancy': (
                    'Current occupancy cannot exceed total capacity.'
                )
            })

    @property
    def available_spaces(self):
        return max(
            0,
            self.total_capacity - self.current_occupancy
        )

    @property
    def is_full(self):
        return self.available_spaces == 0

    def __str__(self):
        return self.name