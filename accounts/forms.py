from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from .models import User


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'first_name', 'password1', 'password2')
        labels = {'first_name': 'First name (optional)'}
        widgets = {
            'username': forms.TextInput(attrs={'autocomplete': 'username'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name'}),
        }

    def clean_username(self):
        username = self.cleaned_data['username']
        if len(username) < 3:
            raise forms.ValidationError('Choose a username with at least 3 characters.')
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('This username is already taken. Choose another.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account already uses this email. Try signing in.')
        return email


class AccountLockoutMixin:
    def clean(self):
        username = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')
        account = User.objects.filter(username__iexact=username).first() if username else None
        now = timezone.now()
        if account and account.locked_until:
            if account.locked_until > now:
                raise ValidationError('This account is locked for 15 minutes after five failed attempts. Try again later.')
            User.objects.filter(pk=account.pk).update(failed_login_count=0, locked_until=None)
        try:
            cleaned = super().clean()
        except ValidationError:
            if account and password:
                with transaction.atomic():
                    locked = User.objects.select_for_update().get(pk=account.pk)
                    locked.failed_login_count += 1
                    if locked.failed_login_count >= 5:
                        locked.locked_until = now + timedelta(minutes=15)
                    locked.save(update_fields=['failed_login_count', 'locked_until'])
                if locked.locked_until:
                    raise ValidationError('This account is locked for 15 minutes after five failed attempts. Try again later.')
            raise
        if account and (account.failed_login_count or account.locked_until):
            User.objects.filter(pk=account.pk).update(failed_login_count=0, locked_until=None)
        return cleaned


class LoginForm(AccountLockoutMixin, AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'The username or password is incorrect. Please try again.',
    }


class AdminLoginForm(AccountLockoutMixin, AdminAuthenticationForm):
    pass


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            'first_name', 'last_name', 'email', 'contact_number',
            'tuning', 'preferred_accidentals', 'default_bpm',
        )
        widgets = {
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name'}),
            'last_name': forms.TextInput(attrs={'autocomplete': 'family-name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'contact_number': forms.TextInput(attrs={'autocomplete': 'tel', 'type': 'tel'}),
            'default_bpm': forms.NumberInput(attrs={'min': 40, 'max': 240}),
        }
        labels = {'contact_number': 'Contact number (optional)'}
        help_texts = {
            'preferred_accidentals': 'Your preferred chord spelling for transposed charts.',
            'default_bpm': 'Choose 40–240 BPM for the practice reader.',
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('An account already uses this email. Choose another.')
        return email


class AccountRoleForm(forms.Form):
    role = forms.ChoiceField(
        label='Account role',
        choices=(('member', 'Member'), ('admin', 'Admin')),
    )

    def __init__(self, *args, account, **kwargs):
        self.account = account
        kwargs.setdefault('initial', {'role': 'admin' if account.is_staff else 'member'})
        super().__init__(*args, **kwargs)

    def save(self):
        self.account.is_staff = self.cleaned_data['role'] == 'admin'
        self.account.save(update_fields=['is_staff'])
        return self.account
