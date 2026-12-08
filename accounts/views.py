from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from civic.models import Article, Bookmark, Claim, Correction, DictionaryTerm, Source
from politicians.models import Party, Politician, Position

from .decorators import role_required
from .forms import EmailLoginForm, ProfileForm, RegisterForm
from .models import User


@require_GET
def home(request):
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url())
    return redirect('accounts:login')


@require_http_methods(['GET', 'POST'])
def register_view(request):
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url())

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Account created successfully. You can now log in.')
            return redirect('accounts:login')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url())

    next_url = request.POST.get('next') or request.GET.get('next', '')

    if request.method == 'POST':
        form = EmailLoginForm(request, request.POST)
        if form.is_valid():
            login(request, form.user)
            messages.success(request, f'Welcome back, {form.user.first_name or form.user.username}!')
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect(form.user.get_dashboard_url())
    else:
        form = EmailLoginForm(request)
    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out.')
    return redirect('accounts:login')


# ---- Role-based dashboards ----

@require_GET
@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    context = User.objects.aggregate(
        total_users=Count('id'),
        admin_count=Count('id', filter=Q(role=User.Role.ADMIN)),
        editor_count=Count('id', filter=Q(role=User.Role.EDITOR)),
        citizen_count=Count('id', filter=Q(role=User.Role.CITIZEN)),
    )
    context.update({
        'politician_count': Politician.objects.count(),
        'party_count': Party.objects.count(),
        'source_count': Source.objects.count(),
        'article_count': Article.objects.count(),
        'term_count': DictionaryTerm.objects.count(),
        'claim_count': Claim.objects.count(),
        'officials_by_position': (
            Position.objects.annotate(official_count=Count('terms__politician', distinct=True))
            .order_by('rank')
        ),
        'officials_by_party': (
            Party.objects.annotate(official_count=Count('politicians', distinct=True))
            .order_by('-official_count', 'name')
        ),
        'independent_count': Politician.objects.filter(party__isnull=True).count(),
        'top_politicians': Politician.objects.select_related('party').order_by('-view_count', 'last_name')[:5],
        'top_terms': DictionaryTerm.objects.order_by('-view_count', 'term')[:5],
        'pending_corrections': Correction.objects.filter(status=Correction.ReviewStatus.PENDING).count(),
        'bookmark_count': Bookmark.objects.count(),
    })
    return render(request, 'dashboards/admin.html', context)


@require_GET
@role_required(User.Role.EDITOR)
def editor_dashboard(request):
    my_pending_corrections = Correction.objects.filter(
        submitted_by=request.user,
        status=Correction.ReviewStatus.PENDING,
    ).count()
    return render(
        request,
        'dashboards/editor.html',
        {'my_pending_corrections': my_pending_corrections},
    )


@require_GET
@role_required(User.Role.CITIZEN)
def citizen_dashboard(request):
    saved_bookmarks = Bookmark.objects.filter(user=request.user).count()
    return render(
        request,
        'dashboards/citizen.html',
        {'saved_bookmarks': saved_bookmarks},
    )


# ---- Profile (always the logged-in user's own; no ID in the URL) ----

@require_GET
@login_required
def profile_view(request):
    return render(request, 'accounts/profile.html')


@require_http_methods(['GET', 'POST'])
@login_required
def profile_edit(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'accounts/profile_edit.html', {'form': form})
