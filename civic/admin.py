from django.contrib import admin

from .models import (
    Article,
    ArticleSource,
    Bookmark,
    Claim,
    ClaimSource,
    Correction,
    DictionaryTerm,
    PoliticianSource,
    Source,
)


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'url', 'created_by', 'created_at')
    search_fields = ('title', 'url')


class ArticleSourceInline(admin.TabularInline):
    model = ArticleSource
    extra = 1


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'status', 'created_by', 'created_at')
    list_filter = ('status',)
    search_fields = ('title', 'summary')
    inlines = [ArticleSourceInline]


@admin.register(DictionaryTerm)
class DictionaryTermAdmin(admin.ModelAdmin):
    list_display = ('term', 'status', 'view_count', 'created_by')
    list_filter = ('status',)
    search_fields = ('term', 'definition')


class ClaimSourceInline(admin.TabularInline):
    model = ClaimSource
    extra = 1


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ('politician', 'claim_text', 'status', 'created_by', 'created_at')
    list_filter = ('status', 'politician')
    search_fields = ('claim_text', 'politician__first_name', 'politician__last_name')
    inlines = [ClaimSourceInline]


@admin.register(PoliticianSource)
class PoliticianSourceAdmin(admin.ModelAdmin):
    list_display = ('politician', 'source')
    search_fields = ('politician__first_name', 'politician__last_name', 'source__title')


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ('user', 'politician', 'article', 'term', 'created_at')
    list_filter = ('created_at',)


@admin.register(Correction)
class CorrectionAdmin(admin.ModelAdmin):
    list_display = ('pk', 'target_type', 'submitted_by', 'status', 'reviewed_by', 'created_at')
    list_filter = ('status',)
    search_fields = ('description',)
