from django.conf import settings
from django.core.validators import MinLengthValidator
from django.db import models
from django.db.models import CheckConstraint, Q, UniqueConstraint
from django.db.models.functions import Lower


class ContentStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    PUBLISHED = 'PUBLISHED', 'Published'
    FLAGGED = 'FLAGGED', 'Flagged'


class Source(models.Model):
    title = models.CharField(
        max_length=255,
        validators=[MinLengthValidator(3, 'Source title must be at least 3 characters long.')],
    )
    url = models.URLField(max_length=500, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='sources_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return self.title


class PoliticianSource(models.Model):
    politician = models.ForeignKey(
        'politicians.Politician',
        on_delete=models.CASCADE,
        related_name='politician_sources',
    )
    source = models.ForeignKey(
        Source,
        on_delete=models.PROTECT,
        related_name='politician_links',
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=['politician', 'source'],
                name='unique_politician_source',
            ),
        ]

    def __str__(self):
        return f'{self.politician} ← {self.source}'


class Article(models.Model):
    title = models.CharField(
        max_length=255,
        validators=[MinLengthValidator(5, 'Headline must be at least 5 characters long.')],
    )
    summary = models.TextField(
        validators=[MinLengthValidator(20, 'Summary must be at least 20 characters long.')],
    )
    status = models.CharField(
        max_length=10,
        choices=ContentStatus.choices,
        default=ContentStatus.DRAFT,
    )
    sources = models.ManyToManyField(
        Source,
        through='ArticleSource',
        related_name='articles',
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='articles_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', 'title']
        constraints = [
            CheckConstraint(
                condition=Q(status__in=['DRAFT', 'PUBLISHED', 'FLAGGED']),
                name='article_valid_status',
            ),
        ]

    def __str__(self):
        return self.title


class ArticleSource(models.Model):
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='article_sources',
    )
    source = models.ForeignKey(
        Source,
        on_delete=models.PROTECT,
        related_name='article_links',
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=['article', 'source'],
                name='unique_article_source',
            ),
        ]

    def __str__(self):
        return f'{self.article} ← {self.source}'


class DictionaryTerm(models.Model):
    term = models.CharField(
        max_length=100,
        unique=True,
        validators=[MinLengthValidator(2, 'Term must be at least 2 characters long.')],
    )
    definition = models.TextField(
        validators=[MinLengthValidator(15, 'Definition must be at least 15 characters long.')],
    )
    status = models.CharField(
        max_length=10,
        choices=ContentStatus.choices,
        default=ContentStatus.DRAFT,
    )
    view_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='terms_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['term']
        constraints = [
            CheckConstraint(
                condition=Q(view_count__gte=0),
                name='dictionary_term_view_count_non_negative',
            ),
            CheckConstraint(
                condition=Q(status__in=['DRAFT', 'PUBLISHED', 'FLAGGED']),
                name='dictionary_term_valid_status',
            ),
            UniqueConstraint(
                Lower('term'),
                name='unique_dictionary_term_ci',
            ),
        ]

    def __str__(self):
        return self.term


class Claim(models.Model):
    """A public claim made by a politician; intentionally stores no verdict (SDD BR-16)."""

    politician = models.ForeignKey(
        'politicians.Politician',
        on_delete=models.CASCADE,
        related_name='claims',
    )
    claim_text = models.TextField(
        validators=[MinLengthValidator(15, 'Claim text must be at least 15 characters long.')],
    )
    status = models.CharField(
        max_length=10,
        choices=ContentStatus.choices,
        default=ContentStatus.DRAFT,
    )
    sources = models.ManyToManyField(
        Source,
        through='ClaimSource',
        related_name='claims',
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='claims_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            CheckConstraint(
                condition=Q(status__in=['DRAFT', 'PUBLISHED', 'FLAGGED']),
                name='claim_valid_status',
            ),
        ]

    @property
    def supporting_sources(self):
        return [cs for cs in self.claim_sources.all() if cs.relationship == ClaimSource.Relationship.SUPPORTS]

    @property
    def conflicting_sources(self):
        return [cs for cs in self.claim_sources.all() if cs.relationship == ClaimSource.Relationship.CONFLICTS]

    def __str__(self):
        snippet = self.claim_text[:60]
        return f'{self.politician}: {snippet}'


class ClaimSource(models.Model):
    class Relationship(models.TextChoices):
        SUPPORTS = 'SUPPORTS', 'Supports'
        CONFLICTS = 'CONFLICTS', 'Conflicts'

    claim = models.ForeignKey(
        Claim,
        on_delete=models.CASCADE,
        related_name='claim_sources',
    )
    source = models.ForeignKey(
        Source,
        on_delete=models.PROTECT,
        related_name='claim_links',
    )
    relationship = models.CharField(
        max_length=10,
        choices=Relationship.choices,
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=['claim', 'source'],
                name='unique_claim_source',
            ),
            CheckConstraint(
                condition=Q(relationship__in=['SUPPORTS', 'CONFLICTS']),
                name='claim_source_valid_relationship',
            ),
        ]

    def __str__(self):
        return f'{self.claim_id} [{self.relationship}] {self.source}'


class Bookmark(models.Model):
    """Saved item for a registered user targeting exactly one politician, article, or term (BR-20, BR-21)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bookmarks',
    )
    politician = models.ForeignKey(
        'politicians.Politician',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='bookmarks',
    )
    article = models.ForeignKey(
        Article,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='bookmarks',
    )
    term = models.ForeignKey(
        DictionaryTerm,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='bookmarks',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            CheckConstraint(
                condition=(
                    Q(politician__isnull=False, article__isnull=True, term__isnull=True)
                    | Q(politician__isnull=True, article__isnull=False, term__isnull=True)
                    | Q(politician__isnull=True, article__isnull=True, term__isnull=False)
                ),
                name='bookmark_exactly_one_target',
            ),
            UniqueConstraint(
                fields=['user', 'politician'],
                condition=Q(politician__isnull=False),
                name='unique_bookmark_user_politician',
            ),
            UniqueConstraint(
                fields=['user', 'article'],
                condition=Q(article__isnull=False),
                name='unique_bookmark_user_article',
            ),
            UniqueConstraint(
                fields=['user', 'term'],
                condition=Q(term__isnull=False),
                name='unique_bookmark_user_term',
            ),
        ]

    @property
    def target_object(self):
        return self.politician or self.article or self.term

    def __str__(self):
        return f'{self.user} → {self.target_object}'


class Correction(models.Model):
    """Correction submitted by an Editor and reviewed by an Administrator (BR-22 to BR-25)."""

    class ReviewStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    politician = models.ForeignKey(
        'politicians.Politician',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='corrections',
    )
    article = models.ForeignKey(
        Article,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='corrections',
    )
    term = models.ForeignKey(
        DictionaryTerm,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='corrections',
    )
    claim = models.ForeignKey(
        Claim,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='corrections',
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='corrections_submitted',
    )
    description = models.TextField(
        validators=[MinLengthValidator(10, 'Correction description must be at least 10 characters long.')],
    )
    status = models.CharField(
        max_length=10,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='corrections_reviewed',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            CheckConstraint(
                condition=(
                    Q(politician__isnull=False, article__isnull=True, term__isnull=True, claim__isnull=True)
                    | Q(politician__isnull=True, article__isnull=False, term__isnull=True, claim__isnull=True)
                    | Q(politician__isnull=True, article__isnull=True, term__isnull=False, claim__isnull=True)
                    | Q(politician__isnull=True, article__isnull=True, term__isnull=True, claim__isnull=False)
                ),
                name='correction_exactly_one_target',
            ),
            CheckConstraint(
                condition=Q(status__in=['PENDING', 'APPROVED', 'REJECTED']),
                name='correction_valid_status',
            ),
            CheckConstraint(
                condition=(
                    Q(status='PENDING', reviewed_by__isnull=True, reviewed_at__isnull=True)
                    | (~Q(status='PENDING') & Q(reviewed_by__isnull=False, reviewed_at__isnull=False))
                ),
                name='correction_review_consistency',
            ),
        ]

    @property
    def target_type(self):
        if self.politician_id:
            return 'Politician'
        if self.article_id:
            return 'News Entry'
        if self.term_id:
            return 'Dictionary Term'
        return 'Claim'

    @property
    def target_label(self):
        if self.politician_id:
            return self.politician.full_name
        if self.article_id:
            return self.article.title
        if self.term_id:
            return self.term.term
        if self.claim_id:
            return str(self.claim)
        return '—'

    def __str__(self):
        return f'Correction #{self.pk} ({self.target_type}: {self.status})'
