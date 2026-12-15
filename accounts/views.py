
import json
import uuid
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect,get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction, IntegrityError
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse, Http404,JsonResponse
from django.contrib.staticfiles.finders import find
from django.utils import translation
from django.conf import settings
from PIL import Image, UnidentifiedImageError
from django.core.cache import cache
from django.core.files.storage import default_storage

from .forms import RegisterForm,IncidentForm,PublicIncidentForm
from .models import Profile,Incident,IncidentStatusHistory, IncidentMedia

def validate_incident_media(upload):
    extension = upload.name.rsplit('.', 1)[-1].lower() if '.' in upload.name else ''

    # Validate photos.
    if extension in ['jpg', 'jpeg', 'png', 'webp']:

        if upload.size > 5 * 1024 * 1024:
            raise ValueError(
                f'{upload.name}: Photo size must not exceed 5 MB.'
            )

        try:
            image = Image.open(upload)
            image.verify()

            if image.format not in ['JPEG', 'PNG', 'WEBP']:
                raise ValueError('Unsupported photo format.')

        except (UnidentifiedImageError, OSError, SyntaxError):
            raise ValueError(
                f'{upload.name}: Invalid or unsupported image.'
            )

        finally:
            upload.seek(0)

        return 'photo'

    # Validate videos.
    elif extension in ['mp4', 'mov', 'webm']:

        if upload.size > 25 * 1024 * 1024:
            raise ValueError(
                f'{upload.name}: Video size must not exceed 25 MB.'
            )

        header = upload.read(12)
        upload.seek(0)

        is_mp4_or_mov = len(header) >= 8 and header[4:8] == b'ftyp'
        is_webm = header.startswith(b'\x1a\x45\xdf\xa3')

        if not (is_mp4_or_mov or is_webm):
            raise ValueError(
                f'{upload.name}: Invalid or unsupported video file.'
            )

        return 'video'

    raise ValueError(
        f'{upload.name}: Only JPG, PNG, WEBP, MP4, MOV and WEBM files are allowed.'
    )

def service_worker(request):
    file_path = find('accounts/service-worker.js')

    if not file_path:
        raise Http404("Service worker file not found.")

    with open(file_path, 'rb') as file:
        response = HttpResponse(
            file.read(),
            content_type='application/javascript'
        )

    response['Service-Worker-Allowed'] = '/'
    response['Cache-Control'] = 'no-cache'

    return response


@require_POST
def change_language(request):
    language = request.POST.get('language')

    if language not in ['en', 'ne']:
        messages.error(request, 'Invalid language selection.')
        return redirect(request.META.get('HTTP_REFERER', 'home'))

    if request.user.is_authenticated:
        # Save the preference to this user's profile.
        profile = request.user.profile
        profile.preferred_language = language
        profile.save(update_fields=['preferred_language'])

    translation.activate(language)

    response = redirect(request.META.get('HTTP_REFERER', 'home'))

    if not request.user.is_authenticated:
        # Save the visitor's temporary language preference.
        response.set_cookie(
            settings.LANGUAGE_COOKIE_NAME,
            language,
            max_age=60 * 60 * 24 * 30,
            samesite='Lax'
        )

    return response



@require_POST
def change_theme(request):
    theme = request.POST.get('theme')

    if theme not in ['light', 'dark']:
        messages.error(request, 'Invalid theme selection.')
        return redirect(request.META.get('HTTP_REFERER', 'home'))

    if request.user.is_authenticated:
        # Save the preference to this user's profile.
        profile = request.user.profile
        profile.theme = theme
        profile.save(update_fields=['theme'])

    response = redirect(request.META.get('HTTP_REFERER', 'home'))

    if not request.user.is_authenticated:
        # Save the visitor's temporary theme preference.
        response.set_cookie(
            'rescueconnect_theme',
            theme,
            max_age=60 * 60 * 24 * 30,
            samesite='Lax'
        )

    return response



def redirect_user(user):
    """Redirect users according to their role."""

    if user.is_superuser or user.is_staff:
        return redirect('/admin/')

    try:
        role = user.profile.role
    except Profile.DoesNotExist:
        return redirect('home')

    if role == 'citizen':
        return redirect('citizen_dashboard')

    if role == 'rescue':
        return redirect('rescue_dashboard')

    return redirect('home')


def register_view(request):
    if request.user.is_authenticated:
        return redirect_user(request.user)

    if request.method == 'POST':
        form = RegisterForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                Profile.objects.create(user=user, role='citizen')

            login(request, user)
            messages.success(
                request,
                'Your account was created successfully.'
            )
            return redirect_user(user)

    else:
        form = RegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect_user(request.user)

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            response = redirect_user(user)

            messages.success(request, 'You are now logged in.')
            return response

    else:
        form = AuthenticationForm(request)

    return render(request, 'accounts/login.html', {'form': form})



@login_required
def logout_view(request):
    if request.method == 'POST':
        logout(request)
        translation.deactivate()

        response = redirect('login')
        response.delete_cookie('rescueconnect_theme')
        response.delete_cookie(settings.LANGUAGE_COOKIE_NAME)

        messages.success(request, 'You have logged out.')
        return response

    return redirect_user(request.user)


def home_view(request):
    return render(request, 'accounts/home.html')

def public_report_incident(request):

    if request.method == 'POST':
        form = PublicIncidentForm(request.POST, request.FILES)

        if form.is_valid():

            # Validate uploaded photos and videos.
            uploaded_media = request.FILES.getlist('media')
            validated_media = []

            try:
                for uploaded_file in uploaded_media:
                    media_type = validate_incident_media(uploaded_file)
                    validated_media.append((uploaded_file, media_type))

            except ValueError as error:
                messages.error(request, str(error))
                return render(
                    request,
                    'accounts/public_report_incident.html',
                    {'form': form}
                )

            # Prepare the anonymous incident.
            incident = form.save(commit=False)
            incident.reporter = None
            incident.status = 'pending'

            # Ensure every public report has a UUID reference.
            if not incident.public_reference:
                incident.public_reference = uuid.uuid4()

            incident.calculate_priority()

            # Save incident, media and initial status history.
            with transaction.atomic():

                incident.save()

                for uploaded_file, media_type in validated_media:
                    IncidentMedia.objects.create(
                        incident=incident,
                        file=uploaded_file,
                        media_type=media_type
                    )

                IncidentStatusHistory.objects.create(
                    incident=incident,
                    status='pending',
                    message='An emergency report was submitted through the public reporting form.',
                    updated_by=None
                )

            messages.success(
                request,
                'Your emergency report has been submitted successfully.'
            )

            return redirect(
                'public_report_confirmation',
                reference=incident.public_reference
            )

    else:
        form = PublicIncidentForm()

    return render(
        request,
        'accounts/public_report_incident.html',
        {'form': form}
    )


@require_POST
def sync_public_offline_report(request):

    # Basic IP-based rate limiting: 60 attempts per hour.
    client_ip = request.META.get('REMOTE_ADDR', 'unknown')
    cache_key = f'public-offline-sync:{client_ip}'

    try:
        if not cache.add(cache_key, 1, timeout=3600):
            try:
                attempts = cache.incr(cache_key)
            except ValueError:
                cache.set(cache_key, 1, timeout=3600)
                attempts = 1

            if attempts > 60:
                response = JsonResponse({
                    'success': False,
                    'message': 'Too many submissions. Please try again later.'
                }, status=429)

                response['Retry-After'] = '3600'
                return response

    except Exception:
        # Do not block emergency reports if the cache is unavailable.
        pass

    # Validate the unique local submission ID.
    try:
        submission_id = uuid.UUID(
            request.POST.get('submission_id', '')
        )
    except (ValueError, TypeError, AttributeError):
        return JsonResponse({
            'success': False,
            'message': 'Invalid submission ID.'
        }, status=400)

    # Check whether this public report was already synchronized.
    existing = Incident.objects.filter(
        submission_id=submission_id
    ).first()

    if existing:
        if (
            existing.reporter_id is not None
            or not existing.public_reference
        ):
            return JsonResponse({
                'success': False,
                'message': 'Submission ID conflict.'
            }, status=409)

        return JsonResponse({
            'success': True,
            'duplicate': True,
            'incident_id': existing.id,
            'public_reference': str(existing.public_reference),
            'message': 'This public report was already synchronized.'
        })

    # Validate report information using the existing public form.
    form = PublicIncidentForm(request.POST)

    if not form.is_valid():
        return JsonResponse({
            'success': False,
            'message': 'Please check the submitted report.',
            'errors': form.errors.get_json_data()
        }, status=400)

    # Collect media files and their stable upload IDs.
    uploaded_media = request.FILES.getlist('media')
    upload_ids = request.POST.getlist('upload_ids')

    if len(uploaded_media) != len(upload_ids):
        return JsonResponse({
            'success': False,
            'message': 'Attachment information is incomplete.'
        }, status=400)

    try:
        parsed_upload_ids = [
            uuid.UUID(value) for value in upload_ids
        ]
    except (ValueError, TypeError, AttributeError):
        return JsonResponse({
            'success': False,
            'message': 'Invalid attachment ID.'
        }, status=400)

    if len(set(parsed_upload_ids)) != len(parsed_upload_ids):
        return JsonResponse({
            'success': False,
            'message': 'Duplicate attachment IDs detected.'
        }, status=400)

    # Validate every media file before saving the incident.
    validated_media = []

    try:
        for uploaded_file, upload_id in zip(
            uploaded_media,
            parsed_upload_ids
        ):
            media_type = validate_incident_media(uploaded_file)

            validated_media.append(
                (uploaded_file, upload_id, media_type)
            )

    except ValueError as error:
        return JsonResponse({
            'success': False,
            'message': str(error)
        }, status=400)

    saved_file_names = []

    try:
        with transaction.atomic():

            # Create the anonymous incident.
            incident = form.save(commit=False)

            incident.reporter = None
            incident.status = 'pending'
            incident.public_reference = uuid.uuid4()
            incident.submission_id = submission_id

            incident.calculate_priority()
            incident.save()

            # Save all validated attachments.
            for uploaded_file, upload_id, media_type in validated_media:

                media_record = IncidentMedia.objects.create(
                    incident=incident,
                    upload_id=upload_id,
                    file=uploaded_file,
                    media_type=media_type
                )

                saved_file_names.append(media_record.file.name)

            # Create initial status history.
            IncidentStatusHistory.objects.create(
                incident=incident,
                status='pending',
                message=(
                    'An emergency report was submitted '
                    'through offline public reporting.'
                ),
                updated_by=None
            )

    except IntegrityError:

        # Remove files written by a transaction that failed.
        for file_name in saved_file_names:
            try:
                default_storage.delete(file_name)
            except Exception:
                pass

        # Handle simultaneous duplicate submissions.
        existing = Incident.objects.filter(
            submission_id=submission_id
        ).first()

        if (
            existing
            and existing.reporter_id is None
            and existing.public_reference
        ):
            return JsonResponse({
                'success': True,
                'duplicate': True,
                'incident_id': existing.id,
                'public_reference': str(existing.public_reference),
                'message': 'This public report was already synchronized.'
            })

        return JsonResponse({
            'success': False,
            'message': 'A submission or attachment ID is already in use.'
        }, status=409)

    except Exception:
        # Clean up uploaded files if database processing fails.
        for file_name in saved_file_names:
            try:
                default_storage.delete(file_name)
            except Exception:
                pass

        raise

    return JsonResponse({
        'success': True,
        'duplicate': False,
        'incident_id': incident.id,
        'public_reference': str(incident.public_reference),
        'message': 'Public emergency report synchronized successfully.'
    }, status=201)


def public_report_confirmation(request, reference):

    incident = get_object_or_404(
        Incident,
        public_reference=reference,
        reporter__isnull=True
    )

    return render(
        request,
        'accounts/public_report_confirmation.html',
        {
            'reference': incident.public_reference,
        }
    )
def public_recent_report_reference(request):
    return render(
        request,
        'accounts/public_recent_report_reference.html'
    )
def public_track_incident(request, reference=None):
    from uuid import UUID

    incident = None
    search_reference = ''
    status_history = []

    if reference:
        incident = get_object_or_404(
            Incident,
            public_reference=reference,
            reporter__isnull=True
        )

        status_history = IncidentStatusHistory.objects.filter(
            incident=incident
        ).order_by('created_at')

    elif request.method == 'POST':
        search_reference = request.POST.get('reference', '').strip()

        try:
            reference_uuid = UUID(search_reference)
            return redirect(
                'public_track_incident_detail',
                reference=reference_uuid
            )
        except (ValueError, TypeError):
            messages.error(
                request,
                'Please enter a valid emergency reference number.'
            )

    return render(
        request,
        'accounts/public_track_incident.html',
        {
            'incident': incident,
            'search_reference': search_reference,
            'status_history': status_history,
        }
    )

@login_required
def citizen_dashboard(request):

    if request.user.is_staff or request.user.is_superuser:
        return redirect('/admin/')

    if not hasattr(request.user, 'profile'):
        raise PermissionDenied

    if request.user.profile.role != 'citizen':
        raise PermissionDenied

    # Get incidents reported by the logged-in citizen.
    incidents = Incident.objects.filter(
        reporter=request.user
    )

    # Calculate report statistics.
    total_reports = incidents.count()

    pending_reports = incidents.filter(
        status='pending'
    ).count()

    resolved_reports = incidents.filter(
        status='resolved'
    ).count()

    # Get the five most recent reports.
    recent_reports = incidents.order_by(
        '-created_at'
    )[:5]
    # Count unread status notifications.
    unread_notifications = IncidentStatusHistory.objects.filter(
        incident__reporter=request.user,
        is_read=False
    ).exclude(
    updated_by=request.user
    ).count()

    context = {
        'total_reports': total_reports,
        'pending_reports': pending_reports,
        'resolved_reports': resolved_reports,
        'recent_reports': recent_reports,
        'unread_notifications': unread_notifications,
    }

    return render(
        request,
        'accounts/citizen_dashboard.html',
        context
    )



@login_required
def rescue_dashboard(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('/admin/')

    if not hasattr(request.user, 'profile'):
        raise PermissionDenied

    if request.user.profile.role != 'rescue':
        raise PermissionDenied

    return render(
        request,
        'accounts/rescue_dashboard.html'
    )


@login_required
def report_incident(request):

    # Only citizens can submit incident reports.
    if request.user.is_staff or request.user.is_superuser:
        return redirect('/admin/')

    if not hasattr(request.user, 'profile'):
        raise PermissionDenied

    if request.user.profile.role != 'citizen':
        raise PermissionDenied

    if request.method == 'POST':
        form = IncidentForm(request.POST, request.FILES)

        if form.is_valid():
                        # Validate uploaded photos and videos before saving the incident.
            uploaded_media = request.FILES.getlist('media')
            validated_media = []

            try:
                for uploaded_file in uploaded_media:
                    media_type = validate_incident_media(uploaded_file)
                    validated_media.append((uploaded_file, media_type))

            except ValueError as error:
                messages.error(request, str(error))
                return render(
                    request,
                    'accounts/report_incident.html',
                    {'form': form}
                )
            incident = form.save(commit=False)

            # Automatically assign the logged-in citizen.
            incident.reporter = request.user

            # Save the incident.
            with transaction.atomic():

              incident.status = 'pending'

              # Calculate incident priority
              incident.calculate_priority()

              incident.save()
              # Save incident photos and videos.
              for uploaded_file, media_type in validated_media:
                  IncidentMedia.objects.create(
                      incident=incident,
                      file=uploaded_file,
                      media_type=media_type
                  )

              # Create initial status history
              IncidentStatusHistory.objects.create(
                incident=incident,
                status='pending',
                message='Your emergency report has been successfully submitted.',
                updated_by=request.user
            )

            messages.success(
                request,
                'Your emergency report has been submitted successfully.'
            )

            return redirect('citizen_dashboard')

    else:
        form = IncidentForm()

    return render(
        request,
        'accounts/report_incident.html',
        {'form': form}
    )

@login_required
@require_POST
def sync_offline_report(request):

    # Only citizens can synchronize incident reports.
    if request.user.is_staff or request.user.is_superuser:
        return JsonResponse(
            {'success': False, 'message': 'Access denied.'},
            status=403
        )

    if not hasattr(request.user, 'profile'):
        return JsonResponse(
            {'success': False, 'message': 'Citizen profile not found.'},
            status=403
        )

    if request.user.profile.role != 'citizen':
        return JsonResponse(
            {'success': False, 'message': 'Access denied.'},
            status=403
        )

    # Read the submitted JSON.
    try:
        payload = json.loads(request.body)

        submission_id = uuid.UUID(str(payload.get('submission_id')))
        report_data = payload.get('data')

        if not isinstance(report_data, dict):
            raise ValueError("Invalid report data.")

    except (json.JSONDecodeError, ValueError, TypeError, AttributeError):
        return JsonResponse(
            {'success': False, 'message': 'Invalid submission data.'},
            status=400
        )

    # Check whether this report was already synchronized.
    existing = Incident.objects.filter(
        submission_id=submission_id
    ).first()

    if existing:
        if existing.reporter_id != request.user.id:
            return JsonResponse(
                {'success': False, 'message': 'Submission ID conflict.'},
                status=409
            )

        return JsonResponse({
            'success': True,
            'duplicate': True,
            'incident_id': existing.id,
            'message': 'This report was already synchronized.'
        })

    # Validate using the existing incident form.
    form = IncidentForm(report_data)

    if not form.is_valid():
        return JsonResponse({
            'success': False,
            'message': 'Please check the submitted report.',
            'errors': form.errors.get_json_data()
        }, status=400)

    try:
        with transaction.atomic():

            incident = form.save(commit=False)
            incident.reporter = request.user
            incident.submission_id = submission_id
            incident.status = 'pending'

            # Use the existing priority calculation.
            incident.calculate_priority()
            incident.save()

            # Create the initial status history.
            IncidentStatusHistory.objects.create(
                incident=incident,
                status='pending',
                message='Your emergency report has been successfully submitted.',
                updated_by=request.user
            )

    except Exception as error:
        # Handle a possible simultaneous duplicate submission.
        existing = Incident.objects.filter(
            submission_id=submission_id
        ).first()

        if existing and existing.reporter_id == request.user.id:
            return JsonResponse({
                'success': True,
                'duplicate': True,
                'incident_id': existing.id,
                'message': 'This report was already synchronized.'
            })

        raise error

    return JsonResponse({
        'success': True,
        'duplicate': False,
        'incident_id': incident.id,
        'message': 'Offline report synchronized successfully.'
    }, status=201)


@login_required
@require_POST
def upload_offline_incident_media(request, incident_id):

    # Only citizens can upload incident attachments.
    if request.user.is_staff or request.user.is_superuser:
        return JsonResponse(
            {'success': False, 'message': 'Access denied.'},
            status=403
        )

    if not hasattr(request.user, 'profile'):
        return JsonResponse(
            {'success': False, 'message': 'Citizen profile not found.'},
            status=403
        )

    if request.user.profile.role != 'citizen':
        return JsonResponse(
            {'success': False, 'message': 'Access denied.'},
            status=403
        )

    # The incident must belong to the logged-in citizen.
    incident = get_object_or_404(
        Incident,
        id=incident_id,
        reporter=request.user
    )

    # Validate the attachment's unique upload ID.
    try:
        upload_id = uuid.UUID(request.POST.get('upload_id', ''))
    except (ValueError, TypeError, AttributeError):
        return JsonResponse(
            {'success': False, 'message': 'Invalid upload ID.'},
            status=400
        )

    # Prevent duplicate attachment uploads.
    existing = IncidentMedia.objects.filter(
        upload_id=upload_id
    ).first()

    if existing:
        if (
            existing.incident_id != incident.id
            or existing.incident.reporter_id != request.user.id
        ):
            return JsonResponse(
                {'success': False, 'message': 'Upload ID conflict.'},
                status=409
            )

        return JsonResponse({
            'success': True,
            'duplicate': True,
            'message': 'Attachment already uploaded.'
        })

    uploaded_file = request.FILES.get('media')

    if not uploaded_file:
        return JsonResponse(
            {'success': False, 'message': 'No attachment received.'},
            status=400
        )

    # Validate file type, signature and size.
    try:
        media_type = validate_incident_media(uploaded_file)
    except ValueError as error:
        return JsonResponse(
            {'success': False, 'message': str(error)},
            status=400
        )

    try:
        with transaction.atomic():
            IncidentMedia.objects.create(
                incident=incident,
                upload_id=upload_id,
                file=uploaded_file,
                media_type=media_type
            )

    except IntegrityError:
        # Another request may have uploaded this attachment simultaneously.
        existing = IncidentMedia.objects.filter(
            upload_id=upload_id
        ).first()

        if (
            existing
            and existing.incident_id == incident.id
            and existing.incident.reporter_id == request.user.id
        ):
            return JsonResponse({
                'success': True,
                'duplicate': True,
                'message': 'Attachment already uploaded.'
            })

        return JsonResponse(
            {'success': False, 'message': 'Upload ID conflict.'},
            status=409
        )

    return JsonResponse({
        'success': True,
        'duplicate': False,
        'message': 'Attachment uploaded successfully.'
    }, status=201)

@login_required
def my_reports(request):

    if request.user.is_staff or request.user.is_superuser:
        return redirect('/admin/')

    if not hasattr(request.user, 'profile'):
        raise PermissionDenied

    if request.user.profile.role != 'citizen':
        raise PermissionDenied

    # Retrieve all reports submitted by this citizen.
    incidents = Incident.objects.filter(
        reporter=request.user
    ).order_by('-created_at')

    # Display 10 reports per page.
    paginator = Paginator(incidents, 10)

    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'total_reports': incidents.count(),
    }

    return render(
        request,
        'accounts/my_reports.html',
        context
    )

@login_required
def incident_detail(request, incident_id):

    if request.user.is_staff or request.user.is_superuser:
        return redirect('/admin/')

    if not hasattr(request.user, 'profile'):
        raise PermissionDenied

    if request.user.profile.role != 'citizen':
        raise PermissionDenied

    incident = get_object_or_404(
        Incident,
        id=incident_id,
        reporter=request.user
    )

    # Mark status updates as read when the citizen opens the report.
    IncidentStatusHistory.objects.filter(
        incident=incident,
        is_read=False
    ).exclude(
        updated_by=request.user
    ).update(is_read=True)

    context = {
        'incident': incident,
    }

    return render(
        request,
        'accounts/incident_detail.html',
        context
    )
@login_required
def notifications(request):

    if request.user.is_staff or request.user.is_superuser:
        return redirect('/admin/')

    if not hasattr(request.user, 'profile'):
        raise PermissionDenied

    if request.user.profile.role != 'citizen':
        raise PermissionDenied

    # Get all status updates for this citizen's incidents.
    notification_list = IncidentStatusHistory.objects.filter(
        incident__reporter=request.user
    ).exclude(
        updated_by=request.user
    ).select_related(
        'incident',
        'updated_by'
    ).order_by('-created_at')

    context = {
        'notifications': notification_list,
        'unread_notifications': notification_list.filter(
            is_read=False
        ).count(),
    }

    return render(
        request,
        'accounts/notifications.html',
        context
    )