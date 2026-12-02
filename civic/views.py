from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from accounts.decorators import role_required
from accounts.models import User
from politicians.models import Politician

from .forms import (
    ArticleForm,
    ClaimForm,
    ClaimSourceFormSet,
    DictionaryTermForm,
    SourceForm,
)
from .models import Article, Claim, ContentStatus, DictionaryTerm, Source

EDITOR_ROLES = (User.Role.EDITOR, User.Role.ADMIN)
MAX_SEARCH_LENGTH = 100
MAX_SEARCH_WORDS = 5


def _require_owner_or_admin(user, obj, label='record'):
    if user.role == User.Role.ADMIN:
        return
    if obj.created_by_id != user.id:
        raise PermissionDenied(f'You can only modify {label}s that you created.')


# ============================================================
# F-05: Shared Sources Management (Editor & Admin)
# ============================================================

@require_GET
@role_required(*EDITOR_ROLES)
def source_list(request):
    sources = Source.objects.annotate(
        politician_count=Count('politician_links', distinct=True),
        article_count=Count('article_links', distinct=True),
        claim_count=Count('claim_links', distinct=True),
    ).order_by('title')
    return render(request, 'civic/source_list.html', {'sources': sources})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def source_create(request):
    if request.method == 'POST':
        form = SourceForm(request.POST)
        if form.is_valid():
            source = form.save(commit=False)
            source.created_by = request.user
            source.save()
            messages.success(request, f'Source "{source.title}" was added.')
            return redirect('civic:source_list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = SourceForm()
    return render(request, 'civic/source_form.html', {'form': form, 'title': 'Add source'})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def source_edit(request, pk):
    source = get_object_or_404(Source, pk=pk)
    if request.method == 'POST':
        form = SourceForm(request.POST, instance=source)
        if form.is_valid():
            source = form.save()
            messages.success(request, f'Source "{source.title}" was updated.')
            return redirect('civic:source_list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = SourceForm(instance=source)
    return render(request, 'civic/source_form.html', {'form': form, 'title': f'Edit {source.title}'})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def source_delete(request, pk):
    source = get_object_or_404(
        Source.objects.annotate(
            politician_count=Count('politician_links', distinct=True),
            article_count=Count('article_links', distinct=True),
            claim_count=Count('claim_links', distinct=True),
        ),
        pk=pk,
    )
    total_links = source.politician_count + source.article_count + source.claim_count
    if request.method == 'POST':
        title = source.title
        try:
            with transaction.atomic():
                source.delete()
        except ProtectedError:
            messages.error(
                request,
                f'Cannot delete "{title}" because it is still linked to existing records (BR-13).',
            )
            return redirect('civic:source_list')
        messages.success(request, f'Source "{title}" was deleted.')
        return redirect('civic:source_list')
    return render(
        request,
        'civic/source_confirm_delete.html',
        {'source': source, 'total_links': total_links},
    )


# ============================================================
# F-03 & F-06: News Entries (Browse, Search, Editor CRUD)
# ============================================================

@require_GET
@login_required
def article_list(request):
    q = request.GET.get('q', '').strip()[:MAX_SEARCH_LENGTH]
    articles = Article.objects.select_related('created_by').prefetch_related('article_sources__source')
    if request.user.role not in EDITOR_ROLES:
        articles = articles.filter(status=ContentStatus.PUBLISHED)
    for word in q.split()[:MAX_SEARCH_WORDS]:
        articles = articles.filter(Q(title__icontains=word) | Q(summary__icontains=word))
    return render(request, 'civic/article_list.html', {'articles': articles, 'q': q})


@require_GET
@login_required
def article_detail(request, pk):
    qs = Article.objects.select_related('created_by').prefetch_related('article_sources__source')
    if request.user.role not in EDITOR_ROLES:
        qs = qs.filter(status=ContentStatus.PUBLISHED)
    article = get_object_or_404(qs, pk=pk)
    return render(request, 'civic/article_detail.html', {'article': article})


@require_GET
@role_required(*EDITOR_ROLES)
def article_manage(request):
    articles = (
        Article.objects.select_related('created_by')
        .annotate(source_count=Count('article_sources', distinct=True))
    )
    return render(request, 'civic/article_manage.html', {'articles': articles})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def article_create(request):
    if request.method == 'POST':
        form = ArticleForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                form.instance.created_by = request.user
                article = form.save()
            messages.success(request, f'News entry "{article.title}" was added.')
            return redirect('civic:article_manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ArticleForm()
    return render(request, 'civic/article_form.html', {'form': form, 'title': 'Add news entry'})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def article_edit(request, pk):
    article = get_object_or_404(Article, pk=pk)
    _require_owner_or_admin(request.user, article, 'news entry')
    if request.method == 'POST':
        form = ArticleForm(request.POST, instance=article)
        if form.is_valid():
            with transaction.atomic():
                article = form.save()
            messages.success(request, f'News entry "{article.title}" was updated.')
            return redirect('civic:article_manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ArticleForm(instance=article)
    return render(request, 'civic/article_form.html', {'form': form, 'title': f'Edit {article.title}'})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def article_delete(request, pk):
    article = get_object_or_404(Article, pk=pk)
    _require_owner_or_admin(request.user, article, 'news entry')
    if request.method == 'POST':
        title = article.title
        with transaction.atomic():
            article.delete()
        messages.success(request, f'News entry "{title}" was deleted.')
        return redirect('civic:article_manage')
    return render(request, 'civic/article_confirm_delete.html', {'article': article})


# ============================================================
# F-04 & F-06: Civic Dictionary (Browse, Search, Editor CRUD)
# ============================================================

@require_GET
@login_required
def dictionary_list(request):
    q = request.GET.get('q', '').strip()[:MAX_SEARCH_LENGTH]
    letter = request.GET.get('letter', '').strip().upper()[:1]
    terms = DictionaryTerm.objects.all()
    if request.user.role not in EDITOR_ROLES:
        terms = terms.filter(status=ContentStatus.PUBLISHED)
    for word in q.split()[:MAX_SEARCH_WORDS]:
        terms = terms.filter(Q(term__icontains=word) | Q(definition__icontains=word))
    if letter and letter.isalpha():
        terms = terms.filter(term__istartswith=letter)
    return render(
        request,
        'civic/dictionary_list.html',
        {
            'terms': terms,
            'q': q,
            'selected_letter': letter,
            'letters': 'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
        },
    )


@require_GET
@login_required
def dictionary_detail(request, pk):
    qs = DictionaryTerm.objects.select_related('created_by')
    if request.user.role not in EDITOR_ROLES:
        qs = qs.filter(status=ContentStatus.PUBLISHED)
    term = get_object_or_404(qs, pk=pk)
    DictionaryTerm.objects.filter(pk=term.pk).update(view_count=F('view_count') + 1)
    term.view_count += 1
    return render(request, 'civic/dictionary_detail.html', {'term': term})


@require_GET
@role_required(*EDITOR_ROLES)
def dictionary_manage(request):
    terms = DictionaryTerm.objects.select_related('created_by')
    return render(request, 'civic/dictionary_manage.html', {'terms': terms})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def dictionary_create(request):
    if request.method == 'POST':
        form = DictionaryTermForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                form.instance.created_by = request.user
                term = form.save()
            messages.success(request, f'Term "{term.term}" was added.')
            return redirect('civic:dictionary_manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = DictionaryTermForm()
    return render(request, 'civic/dictionary_form.html', {'form': form, 'title': 'Add civic term'})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def dictionary_edit(request, pk):
    term = get_object_or_404(DictionaryTerm, pk=pk)
    _require_owner_or_admin(request.user, term, 'dictionary term')
    if request.method == 'POST':
        form = DictionaryTermForm(request.POST, instance=term)
        if form.is_valid():
            with transaction.atomic():
                term = form.save()
            messages.success(request, f'Term "{term.term}" was updated.')
            return redirect('civic:dictionary_manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = DictionaryTermForm(instance=term)
    return render(request, 'civic/dictionary_form.html', {'form': form, 'title': f'Edit {term.term}'})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def dictionary_delete(request, pk):
    term = get_object_or_404(DictionaryTerm, pk=pk)
    _require_owner_or_admin(request.user, term, 'dictionary term')
    if request.method == 'POST':
        name = term.term
        with transaction.atomic():
            term.delete()
        messages.success(request, f'Term "{name}" was deleted.')
        return redirect('civic:dictionary_manage')
    return render(request, 'civic/dictionary_confirm_delete.html', {'term': term})


# ============================================================
# F-07: Claim Comparison (No True/False Verdict — BR-16)
# ============================================================

@require_GET
@login_required
def claim_list(request):
    q = request.GET.get('q', '').strip()[:MAX_SEARCH_LENGTH]
    politician_id = request.GET.get('politician', '').strip()

    claims = Claim.objects.select_related('politician').prefetch_related('claim_sources__source')
    if request.user.role not in EDITOR_ROLES:
        claims = claims.filter(status=ContentStatus.PUBLISHED)
    for word in q.split()[:MAX_SEARCH_WORDS]:
        claims = claims.filter(
            Q(claim_text__icontains=word)
            | Q(politician__first_name__icontains=word)
            | Q(politician__last_name__icontains=word)
        )
    if politician_id.isdigit():
        claims = claims.filter(politician_id=int(politician_id))

    politicians = Politician.objects.all()
    if request.user.role not in EDITOR_ROLES:
        politicians = politicians.filter(status=Politician.Status.PUBLISHED)

    return render(
        request,
        'civic/claim_list.html',
        {
            'claims': claims,
            'politicians': politicians,
            'q': q,
            'selected_politician': politician_id,
        },
    )


@require_GET
@login_required
def claim_detail(request, pk):
    qs = Claim.objects.select_related('politician', 'created_by').prefetch_related('claim_sources__source')
    if request.user.role not in EDITOR_ROLES:
        qs = qs.filter(status=ContentStatus.PUBLISHED)
    claim = get_object_or_404(qs, pk=pk)
    return render(request, 'civic/claim_detail.html', {'claim': claim})


@require_GET
@role_required(*EDITOR_ROLES)
def claim_manage(request):
    claims = (
        Claim.objects.select_related('politician', 'created_by')
        .prefetch_related('claim_sources__source')
    )
    return render(request, 'civic/claim_manage.html', {'claims': claims})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def claim_create(request):
    if request.method == 'POST':
        form = ClaimForm(request.POST)
        form_valid = form.is_valid()
        require_source = (
            form_valid and form.cleaned_data.get('status') == ContentStatus.PUBLISHED
        )
        source_formset = ClaimSourceFormSet(
            request.POST,
            prefix='sources',
            require_source=require_source,
        )
        formset_valid = source_formset.is_valid()
        if form_valid and formset_valid:
            with transaction.atomic():
                form.instance.created_by = request.user
                claim = form.save()
                source_formset.instance = claim
                source_formset.save()
            messages.success(request, 'Claim comparison record was added.')
            return redirect('civic:claim_manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ClaimForm()
        source_formset = ClaimSourceFormSet(prefix='sources')
    return render(
        request,
        'civic/claim_form.html',
        {'form': form, 'source_formset': source_formset, 'title': 'Add claim comparison'},
    )


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def claim_edit(request, pk):
    claim = get_object_or_404(Claim, pk=pk)
    _require_owner_or_admin(request.user, claim, 'claim')
    if request.method == 'POST':
        form = ClaimForm(request.POST, instance=claim)
        form_valid = form.is_valid()
        require_source = (
            form_valid and form.cleaned_data.get('status') == ContentStatus.PUBLISHED
        )
        source_formset = ClaimSourceFormSet(
            request.POST,
            instance=claim,
            prefix='sources',
            require_source=require_source,
        )
        formset_valid = source_formset.is_valid()
        if form_valid and formset_valid:
            with transaction.atomic():
                claim = form.save()
                source_formset.instance = claim
                source_formset.save()
            messages.success(request, 'Claim comparison record was updated.')
            return redirect('civic:claim_manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ClaimForm(instance=claim)
        source_formset = ClaimSourceFormSet(instance=claim, prefix='sources')
    return render(
        request,
        'civic/claim_form.html',
        {'form': form, 'source_formset': source_formset, 'title': 'Edit claim comparison'},
    )


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def claim_delete(request, pk):
    claim = get_object_or_404(Claim.objects.select_related('politician'), pk=pk)
    _require_owner_or_admin(request.user, claim, 'claim')
    if request.method == 'POST':
        with transaction.atomic():
            claim.delete()
        messages.success(request, 'Claim comparison record was deleted.')
        return redirect('civic:claim_manage')
    return render(request, 'civic/claim_confirm_delete.html', {'claim': claim})
