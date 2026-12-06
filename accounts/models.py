from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    class Accidentals(models.TextChoices):
        SHARPS = 'sharps', 'Sharps (F♯, C♯)'
        FLATS = 'flats', 'Flats (B♭, E♭)'

    username = models.CharField('username', max_length=30, unique=True, validators=[UnicodeUsernameValidator()])
    email = models.EmailField(unique=True)
    contact_number = models.CharField(max_length=30, blank=True)
    tuning = models.CharField(max_length=8, choices=[('standard', 'Standard (E A D G B E)')], default='standard')
    preferred_accidentals = models.CharField(
        max_length=6, choices=Accidentals, default=Accidentals.SHARPS,
    )
    default_bpm = models.PositiveSmallIntegerField(
        'default tempo (BPM)', default=100,
        validators=[MinValueValidator(40), MaxValueValidator(240)],
    )
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower('email'), name='accounts_email_ci_unique'),
            models.UniqueConstraint(Lower('username'), name='accounts_username_ci_unique'),
            models.CheckConstraint(
                condition=models.Q(default_bpm__gte=40, default_bpm__lte=240),
                name='accounts_bpm_range',
            ),
        ]

    @property
    def display_name(self):
        return self.first_name or self.username
