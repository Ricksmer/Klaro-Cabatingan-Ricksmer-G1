from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F, ProtectedError, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.decorators import role_required
from accounts.models import User
from politicians.models import Politician

from .forms import (
    ArticleForm,
    ClaimForm,
    ClaimSourceFormSet,
    CorrectionForm,
    DictionaryTermForm,
    SourceForm,
)
from .models import Article, Bookmark, Claim, ContentStatus, Correction, DictionaryTerm, Source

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
    is_bookmarked = Bookmark.objects.filter(user=request.user, article=article).exists()
    return render(
        request,
        'civic/article_detail.html',
        {'article': article, 'is_bookmarked': is_bookmarked},
    )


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
    is_bookmarked = Bookmark.objects.filter(user=request.user, term=term).exists()
    return render(
        request,
        'civic/dictionary_detail.html',
        {'term': term, 'is_bookmarked': is_bookmarked},
    )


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


# ============================================================
# F-09: Bookmarks (Saved Politicians, News Entries, Civic Terms)
# ============================================================

@require_GET
@login_required
def bookmark_list(request):
    user_bookmarks = Bookmark.objects.filter(user=request.user).select_related(
        'politician__party',
        'article',
        'term',
    )
    politician_bookmarks = [b for b in user_bookmarks if b.politician_id]
    article_bookmarks = [b for b in user_bookmarks if b.article_id]
    term_bookmarks = [b for b in user_bookmarks if b.term_id]
    return render(
        request,
        'civic/bookmark_list.html',
        {
            'politician_bookmarks': politician_bookmarks,
            'article_bookmarks': article_bookmarks,
            'term_bookmarks': term_bookmarks,
            'total_bookmarks': len(politician_bookmarks) + len(article_bookmarks) + len(term_bookmarks),
        },
    )


@require_POST
@login_required
def bookmark_toggle(request, target_type, pk):
    is_editor = request.user.role in EDITOR_ROLES

    if target_type == 'politician':
        qs = Politician.objects.all()
        if not is_editor:
            qs = qs.filter(status=Politician.Status.PUBLISHED)
        target = get_object_or_404(qs, pk=pk)
        lookup = {'user': request.user, 'politician': target}
        label = target.full_name
        fallback = ('politicians:detail', {'pk': target.pk})
    elif target_type == 'article':
        qs = Article.objects.all()
        if not is_editor:
            qs = qs.filter(status=ContentStatus.PUBLISHED)
        target = get_object_or_404(qs, pk=pk)
        lookup = {'user': request.user, 'article': target}
        label = target.title
        fallback = ('civic:article_detail', {'pk': target.pk})
    elif target_type == 'term':
        qs = DictionaryTerm.objects.all()
        if not is_editor:
            qs = qs.filter(status=ContentStatus.PUBLISHED)
        target = get_object_or_404(qs, pk=pk)
        lookup = {'user': request.user, 'term': target}
        label = target.term
        fallback = ('civic:dictionary_detail', {'pk': target.pk})
    else:
        raise Http404('Unknown bookmark target.')

    with transaction.atomic():
        existing = Bookmark.objects.filter(**lookup).first()
        if existing:
            existing.delete()
            messages.success(request, f'Removed "{label}" from your bookmarks.')
        else:
            Bookmark.objects.create(**lookup)
            messages.success(request, f'Saved "{label}" to your bookmarks.')

    next_url = request.POST.get('next', '').strip()
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(fallback[0], **fallback[1])


# ============================================================
# F-08: Correction Submission (Editor) & Review Queue (Admin)
# ============================================================

@require_GET
@role_required(*EDITOR_ROLES)
def correction_list(request):
    status_filter = request.GET.get('status', '').strip().upper()
    corrections = Correction.objects.select_related(
        'politician',
        'article',
        'term',
        'claim__politician',
        'submitted_by',
        'reviewed_by',
    )
    if request.user.role == User.Role.EDITOR:
        corrections = corrections.filter(submitted_by=request.user)
    if status_filter in (
        Correction.ReviewStatus.PENDING,
        Correction.ReviewStatus.APPROVED,
        Correction.ReviewStatus.REJECTED,
    ):
        corrections = corrections.filter(status=status_filter)

    return render(
        request,
        'civic/correction_list.html',
        {
            'corrections': corrections,
            'selected_status': status_filter,
        },
    )


@require_http_methods(['GET', 'POST'])
@role_required(User.Role.EDITOR)
def correction_create(request):
    """BR-23: Only Content Editors can submit corrections."""
    initial = {}
    for field in ('politician', 'article', 'term', 'claim'):
        val = request.GET.get(field, '').strip()
        if val.isdigit():
            initial[field] = int(val)

    if request.method == 'POST':
        form = CorrectionForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                correction = form.save(commit=False)
                correction.submitted_by = request.user
                correction.status = Correction.ReviewStatus.PENDING
                correction.save()
            messages.success(
                request,
                f'Correction #{correction.pk} submitted for Administrator review.',
            )
            return redirect('civic:correction_list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = CorrectionForm(initial=initial)

    return render(
        request,
        'civic/correction_form.html',
        {'form': form, 'title': 'Submit correction'},
    )


@require_POST
@role_required(User.Role.ADMIN)
def correction_review(request, pk):
    """BR-24 & BR-25: Only Administrators can review and mark APPROVED or REJECTED."""
    correction = get_object_or_404(Correction, pk=pk)
    if correction.status != Correction.ReviewStatus.PENDING:
        messages.error(request, f'Correction #{correction.pk} has already been reviewed.')
        return redirect('civic:correction_list')

    decision = request.POST.get('decision', '').strip().upper()
    if decision not in (Correction.ReviewStatus.APPROVED, Correction.ReviewStatus.REJECTED):
        messages.error(request, 'Invalid review decision. Choose Approved or Rejected.')
        return redirect('civic:correction_list')

    with transaction.atomic():
        correction.status = decision
        correction.reviewed_by = request.user
        correction.reviewed_at = timezone.now()
        correction.save(update_fields=['status', 'reviewed_by', 'reviewed_at'])

    messages.success(
        request,
        f'Correction #{correction.pk} marked as {correction.get_status_display()}.',
    )
    return redirect('civic:correction_list')
