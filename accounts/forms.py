
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm

from .models import Incident, EvacuationCenter


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']

        if commit:
            user.save()

        return user


class IncidentForm(forms.ModelForm):

    class Meta:
        model = Incident

        fields = [
            'incident_type',
            'severity',
            'description',
            'location',
            'latitude',
            'longitude',
            'people_affected',
            'people_trapped',
            'people_injured',
        ]

        widgets = {
            'incident_type': forms.Select(attrs={
                'class': 'form-control',
            }),

            'severity': forms.Select(attrs={
                'class': 'form-control',
            }),

            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Describe the emergency and people affected...',
            }),

            'location': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter your location or nearby landmark',
            }),

            'latitude': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': 'any',
                'placeholder': 'Optional GPS latitude',
            }),

            'longitude': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': 'any',
                'placeholder': 'Optional GPS longitude',
            }),
            'people_affected': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': '1',
                'placeholder': 'Number of people affected',
            }),

            'people_trapped': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
                'placeholder': 'Number of people trapped',
            }),

            'people_injured': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
                'placeholder': 'Number of people injured',
            }),
        }
class PublicIncidentForm(forms.ModelForm):

    reporter_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your full name',
        })
    )

    reporter_phone = forms.CharField(
        max_length=20,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your contact number',
            'type': 'tel',
        })
    )

    class Meta(IncidentForm.Meta):
        fields = [
            'reporter_name',
            'reporter_phone',
            'incident_type',
            'severity',
            'description',
            'location',
            'latitude',
            'longitude',
            'people_affected',
            'people_trapped',
            'people_injured',
        ]

        widgets = {
            **IncidentForm.Meta.widgets,
        }




class EvacuationCenterForm(forms.ModelForm):

    class Meta:
        model = EvacuationCenter

        fields = [
            'name',
            'description',
            'address',
            'latitude',
            'longitude',
            'total_capacity',
            'current_occupancy',
            'contact_person',
            'contact_phone',
            'facilities',
            'status',
        ]

        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter evacuation center name',
            }),

            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Describe the evacuation center',
            }),

            'address': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter full address',
            }),

            'latitude': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': 'any',
                'placeholder': 'Optional GPS latitude',
            }),

            'longitude': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': 'any',
                'placeholder': 'Optional GPS longitude',
            }),

            'total_capacity': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': '1',
            }),

            'current_occupancy': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
            }),

            'contact_person': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Contact person name',
            }),

            'contact_phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Contact phone number',
            }),

            'facilities': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Food, water, toilets, medical support, etc.',
            }),

            'status': forms.Select(attrs={
                'class': 'form-control',
            }),
        }