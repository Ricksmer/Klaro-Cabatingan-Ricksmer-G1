from datetime import date
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models import CheckConstraint, F, Q, UniqueConstraint
from django.db.models.functions import Lower
from django.templatetags.static import static

NAME_VALIDATOR = RegexValidator(
    r"^[A-Za-zÀ-ÖØ-öø-ÿÑñ][A-Za-zÀ-ÖØ-öø-ÿÑñ\s.'\-]*$",
    'Enter a valid name using letters, spaces, periods, hyphens, or apostrophes.',
)


def validate_past_birth_date(value):
    if value >= date.today():
        raise ValidationError('Birth date must be in the past.')
    if value < date(1900, 1, 1):
        raise ValidationError('Birth date must be in or after 1900.')


class Party(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        validators=[MinLengthValidator(2)],
    )
    abbreviation = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'parties'

    def __str__(self):
        return self.name


class Position(models.Model):
    name = models.CharField(max_length=50, unique=True)
    rank = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['rank']

    def __str__(self):
        return self.name


class Politician(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PUBLISHED = 'PUBLISHED', 'Published'
        FLAGGED = 'FLAGGED', 'Flagged'

    first_name = models.CharField(
        max_length=100,
        validators=[MinLengthValidator(2), NAME_VALIDATOR],
    )
    last_name = models.CharField(
        max_length=100,
        validators=[MinLengthValidator(2), NAME_VALIDATOR],
    )
    party = models.ForeignKey(
        Party,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='politicians',
    )
    birth_date = models.DateField(validators=[validate_past_birth_date])
    biography = models.TextField(
        validators=[MinLengthValidator(20, 'Biography must be at least 20 characters long.')],
    )
    photo = models.ImageField(upload_to='politician_photos/', blank=True, null=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    view_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='politicians_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['last_name', 'first_name']
        constraints = [
            UniqueConstraint(
                Lower('first_name'),
                Lower('last_name'),
                'birth_date',
                name='unique_politician_identity',
            ),
            CheckConstraint(
                condition=Q(view_count__gte=0),
                name='politician_view_count_non_negative',
            ),
            CheckConstraint(
                condition=Q(status__in=['DRAFT', 'PUBLISHED', 'FLAGGED']),
                name='politician_valid_status',
            ),
        ]

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'

    @property
    def has_photo(self):
        if not self.photo or not self.photo.name:
            return False
        try:
            return self.photo.storage.exists(self.photo.name)
        except OSError:
            return False

    @property
    def photo_url(self):
        if self.has_photo:
            return self.photo.url
        slug = re.sub(r'[^a-z0-9]+', '-', self.full_name.lower()).strip('-')
        rel_path = f'img/politicians/{slug}.jpg'
        if (settings.BASE_DIR / 'static' / rel_path).is_file():
            return static(rel_path)
        return None

    @property
    def current_term(self):
        terms = list(self.terms.all())  # uses prefetch cache when available
        return terms[0] if terms else None

    def __str__(self):
        return self.full_name


class TermOfOffice(models.Model):
    politician = models.ForeignKey(
        Politician,
        on_delete=models.CASCADE,
        related_name='terms',
    )
    position = models.ForeignKey(
        Position,
        on_delete=models.PROTECT,
        related_name='terms',
    )
    start_year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1935), MaxValueValidator(2100)],
    )
    end_year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1935), MaxValueValidator(2100)],
    )

    class Meta:
        ordering = ['-start_year']
        verbose_name_plural = 'terms of office'
        constraints = [
            CheckConstraint(
                condition=Q(end_year__gte=F('start_year')),
                name='term_end_gte_start',
            ),
            CheckConstraint(
                condition=Q(end_year__lte=F('start_year') + 6),
                name='term_max_six_years',
            ),
            UniqueConstraint(
                fields=['politician', 'position', 'start_year'],
                name='unique_politician_position_start',
            ),
        ]

    def __str__(self):
        return f'{self.politician} - {self.position} ({self.start_year}-{self.end_year})'
