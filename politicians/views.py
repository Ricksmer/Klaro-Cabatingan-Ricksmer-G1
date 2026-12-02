from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Prefetch, Q, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from accounts.decorators import role_required
from accounts.models import User
from civic.models import Bookmark, Claim, ContentStatus

from .forms import PartyForm, PoliticianForm, TermOfOfficeFormSet
from .models import Party, Politician, Position, TermOfOffice

EDITOR_ROLES = (User.Role.EDITOR, User.Role.ADMIN)
MAX_SEARCH_LENGTH = 100
MAX_SEARCH_WORDS = 5


def _require_politician_owner_or_admin(user, politician):
    """Admins can manage all profiles; Editors can only edit/delete records they created."""
    if user.role == User.Role.ADMIN:
        return
    if politician.created_by_id != user.id:
        raise PermissionDenied('You can only modify politician profiles that you created.')


@require_GET
@role_required(*EDITOR_ROLES)
def manage_list(request):
    politicians = (
        Politician.objects.select_related('party', 'created_by')
        .prefetch_related('terms__position')
    )
    return render(request, 'politicians/manage_list.html', {'politicians': politicians})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def politician_create(request):
    if request.method == 'POST':
        form = PoliticianForm(request.POST, request.FILES)
        form_valid = form.is_valid()
        birth_date = form.cleaned_data.get('birth_date') if form_valid else None
        term_formset = TermOfOfficeFormSet(
            request.POST,
            prefix='terms',
            birth_date=birth_date,
        )
        formset_valid = term_formset.is_valid()
        if form_valid and formset_valid:
            with transaction.atomic():
                form.instance.created_by = request.user
                politician = form.save()
                term_formset.instance = politician
                term_formset.save()
            messages.success(request, f'{politician.full_name} was added.')
            return redirect('politicians:manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = PoliticianForm()
        term_formset = TermOfOfficeFormSet(prefix='terms')
    return render(request, 'politicians/form.html', {
        'form': form,
        'term_formset': term_formset,
        'title': 'Add politician',
    })


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def politician_edit(request, pk):
    politician = get_object_or_404(Politician, pk=pk)
    _require_politician_owner_or_admin(request.user, politician)
    if request.method == 'POST':
        form = PoliticianForm(request.POST, request.FILES, instance=politician)
        form_valid = form.is_valid()
        birth_date = form.cleaned_data.get('birth_date') if form_valid else politician.birth_date
        term_formset = TermOfOfficeFormSet(
            request.POST,
            instance=politician,
            prefix='terms',
            birth_date=birth_date,
        )
        formset_valid = term_formset.is_valid()
        if form_valid and formset_valid:
            with transaction.atomic():
                politician = form.save()
                term_formset.instance = politician
                term_formset.save()
            messages.success(request, f'{politician.full_name} was updated.')
            return redirect('politicians:manage')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = PoliticianForm(instance=politician)
        term_formset = TermOfOfficeFormSet(instance=politician, prefix='terms')
    return render(request, 'politicians/form.html', {
        'form': form,
        'term_formset': term_formset,
        'title': f'Edit {politician.full_name}',
    })


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def politician_delete(request, pk):
    politician = get_object_or_404(Politician, pk=pk)
    _require_politician_owner_or_admin(request.user, politician)
    if request.method == 'POST':
        name = politician.full_name
        photo = politician.photo
        with transaction.atomic():
            politician.delete()
        if photo and photo.name:
            photo.delete(save=False)
        messages.success(request, f'{name} was deleted.')
        return redirect('politicians:manage')
    return render(request, 'politicians/confirm_delete.html', {'politician': politician})


# ---- Party management (Editor & Admin) ----

@require_GET
@role_required(*EDITOR_ROLES)
def party_list(request):
    parties = Party.objects.annotate(member_count=Count('politicians')).order_by('name')
    return render(request, 'politicians/party_list.html', {'parties': parties})


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def party_create(request):
    if request.method == 'POST':
        form = PartyForm(request.POST)
        if form.is_valid():
            party = form.save()
            messages.success(request, f'Party "{party.name}" was added.')
            return redirect('politicians:party_list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = PartyForm()
    return render(request, 'politicians/party_form.html', {
        'form': form,
        'title': 'Add party',
    })


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def party_edit(request, pk):
    party = get_object_or_404(Party, pk=pk)
    if request.method == 'POST':
        form = PartyForm(request.POST, instance=party)
        if form.is_valid():
            party = form.save()
            messages.success(request, f'Party "{party.name}" was updated.')
            return redirect('politicians:party_list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = PartyForm(instance=party)
    return render(request, 'politicians/party_form.html', {
        'form': form,
        'title': f'Edit {party.name}',
    })


@require_http_methods(['GET', 'POST'])
@role_required(*EDITOR_ROLES)
def party_delete(request, pk):
    party = get_object_or_404(
        Party.objects.annotate(member_count=Count('politicians')),
        pk=pk,
    )
    if request.method == 'POST':
        name = party.name
        with transaction.atomic():
            party.delete()
        messages.success(request, f'Party "{name}" was deleted.')
        return redirect('politicians:party_list')
    return render(request, 'politicians/party_confirm_delete.html', {'party': party})


# ---- Authenticated directory & detail views ----

@require_GET
@login_required
def directory(request):
    q = request.GET.get('q', '').strip()[:MAX_SEARCH_LENGTH]
    position_id = request.GET.get('position', '').strip()

    latest_rank = (
        TermOfOffice.objects.filter(politician=OuterRef('pk'))
        .order_by('-start_year')
        .values('position__rank')[:1]
    )
    politicians = (
        Politician.objects.select_related('party')
        .prefetch_related('terms__position')
        .annotate(rank=Subquery(latest_rank))
        .order_by('rank', 'last_name', 'first_name')
    )
    if request.user.role not in EDITOR_ROLES:
        politicians = politicians.filter(status=Politician.Status.PUBLISHED)

    for word in q.split()[:MAX_SEARCH_WORDS]:
        politicians = politicians.filter(
            Q(first_name__icontains=word)
            | Q(last_name__icontains=word)
            | Q(party__name__icontains=word)
            | Q(party__abbreviation__icontains=word)
        )

    if position_id.isdigit():
        politicians = politicians.filter(
            Exists(TermOfOffice.objects.filter(
                politician=OuterRef('pk'), position_id=int(position_id),
            ))
        )

    return render(request, 'politicians/directory.html', {
        'politicians': politicians,
        'positions': Position.objects.all(),
        'q': q,
        'selected_position': position_id,
    })


@require_GET
@login_required
def detail(request, pk):
    claims_qs = Claim.objects.prefetch_related('claim_sources__source')
    if request.user.role not in EDITOR_ROLES:
        claims_qs = claims_qs.filter(status=ContentStatus.PUBLISHED)

    qs = Politician.objects.select_related('party', 'created_by').prefetch_related(
        'terms__position',
        'politician_sources__source',
        Prefetch('claims', queryset=claims_qs),
    )
    if request.user.role not in EDITOR_ROLES:
        qs = qs.filter(status=Politician.Status.PUBLISHED)

    politician = get_object_or_404(qs, pk=pk)
    Politician.objects.filter(pk=politician.pk).update(view_count=F('view_count') + 1)
    politician.view_count += 1
    is_bookmarked = Bookmark.objects.filter(user=request.user, politician=politician).exists()
    return render(
        request,
        'politicians/detail.html',
        {'politician': politician, 'is_bookmarked': is_bookmarked},
    )
