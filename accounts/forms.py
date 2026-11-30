from pathlib import Path

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.core.files.uploadedfile import UploadedFile

from .models import User

MAX_PROFILE_PHOTO_BYTES = 2 * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp'}


class RegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('first_name', 'last_name', 'username', 'email', 'contact_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].required = True

    def clean_first_name(self):
        value = ' '.join((self.cleaned_data.get('first_name') or '').split())
        if not value:
            raise forms.ValidationError('First name is required.')
        return value

    def clean_last_name(self):
        value = ' '.join((self.cleaned_data.get('last_name') or '').split())
        if not value:
            raise forms.ValidationError('Last name is required.')
        return value

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CITIZEN  # self-registration is always Citizen
        if commit:
            user.save()
        return user


class EmailLoginForm(forms.Form):
    email = forms.EmailField(label='Email')
    password = forms.CharField(label='Password', widget=forms.PasswordInput)

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get('email') or '').strip()
        password = cleaned.get('password')
        if email and password:
            account = User.objects.filter(email__iexact=email).first()
            user = None
            if account:
                user = authenticate(self.request, username=account.username, password=password)
            if user is None:
                raise forms.ValidationError('Invalid email or password.')
            self.user = user
        return cleaned


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'contact_number', 'profile_photo')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].required = True

    def clean_first_name(self):
        value = ' '.join((self.cleaned_data.get('first_name') or '').split())
        if not value:
            raise forms.ValidationError('First name is required.')
        return value

    def clean_last_name(self):
        value = ' '.join((self.cleaned_data.get('last_name') or '').split())
        if not value:
            raise forms.ValidationError('Last name is required.')
        return value

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Another account already uses this email.')
        return email

    def clean_profile_photo(self):
        photo = self.cleaned_data.get('profile_photo')
        if isinstance(photo, UploadedFile):
            if photo.size > MAX_PROFILE_PHOTO_BYTES:
                raise forms.ValidationError('Photo must be 2 MB or smaller.')
            ext = Path(photo.name).suffix.lower()
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                raise forms.ValidationError('Upload a JPG, PNG, or WEBP image.')
            content_type = getattr(photo, 'content_type', None)
            if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
                raise forms.ValidationError('Upload a valid JPG, PNG, or WEBP image file.')
        return photo
