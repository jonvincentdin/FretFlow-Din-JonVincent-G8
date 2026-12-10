from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import BooleanField, Case, Q, Value, When
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from django.utils import timezone

from setlists.models import StageSession

from .forms import AccountRoleForm, LoginForm, ProfileForm, RegistrationForm
from .models import User


class SignInView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.session['login_started_at'] = timezone.now().timestamp()
        self.request.session.set_expiry(24 * 60 * 60)
        StageSession.objects.filter(owner=self.request.user, status=StageSession.Status.ACTIVE).update(status=StageSession.Status.ENDED, ended_at=timezone.now())
        return response


class SignOutView(LogoutView):
    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.session.session_key:
            StageSession.objects.filter(owner=request.user, status=StageSession.Status.ACTIVE, login_session_key=request.session.session_key).update(status=StageSession.Status.ENDED, ended_at=timezone.now())
        return super().post(request, *args, **kwargs)


@require_http_methods(['GET', 'POST'])
def register(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    form = RegistrationForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            form.add_error(None, 'That username or email was just taken. Please choose another.')
        else:
            login(request, user)
            request.session['login_started_at'] = timezone.now().timestamp()
            request.session.set_expiry(24 * 60 * 60)
            messages.success(request, 'Your account is ready. Welcome to FretFlow!')
            return redirect('accounts:dashboard')
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def dashboard(request):
    destination = 'accounts:admin_dashboard' if request.user.is_staff else 'accounts:member_dashboard'
    return redirect(destination)


@login_required
def member_dashboard(request):
    if request.user.is_staff:
        raise PermissionDenied
    songs = request.user.songs.defer('content').annotate(
        has_chart=Case(When(content='', then=Value(False)), default=Value(True), output_field=BooleanField()),
    )
    return render(request, 'accounts/member_dashboard.html', {
        'song_count': songs.count(), 'recent_songs': songs[:5],
        'setlist_count': request.user.setlists.count(),
        'recent_setlists': request.user.setlists.all()[:3],
        'active_stage': request.user.stage_sessions.filter(status=StageSession.Status.ACTIVE, login_session_key=request.session.session_key).select_related('setlist').first(),
    })


@login_required
def admin_dashboard(request):
    if not request.user.is_staff:
        raise PermissionDenied
    return render(request, 'accounts/admin_dashboard.html')


@login_required
@require_http_methods(['GET'])
def admin_accounts(request):
    if not request.user.is_staff:
        raise PermissionDenied
    query = request.GET.get('q', '').strip()[:150]
    accounts = User.objects.order_by('-date_joined', '-pk')
    if query:
        accounts = accounts.filter(Q(username__icontains=query) | Q(email__icontains=query))
    page = Paginator(accounts, 20).get_page(request.GET.get('page'))
    return render(request, 'accounts/admin_accounts.html', {
        'page_obj': page, 'query': query, 'account_count': User.objects.count(),
    })


@login_required
@require_http_methods(['GET', 'POST'])
def admin_account_detail(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    account = get_object_or_404(User, pk=pk)
    can_change_role = account.pk != request.user.pk and not account.is_superuser
    role_notice = ''
    role_form = None
    if account.pk == request.user.pk:
        role_notice = 'You cannot change your own role.'
    elif account.is_superuser:
        role_notice = 'Superuser access cannot be changed here.'
    else:
        role_form = AccountRoleForm(request.POST if request.method == 'POST' else None, account=account)
        if request.method == 'POST' and role_form.is_valid():
            was_admin = account.is_staff
            role_form.save()
            role_name = 'Admin' if account.is_staff else 'Member'
            if was_admin != account.is_staff:
                messages.success(request, f'{account.username} is now a {role_name}.')
            else:
                messages.info(request, f'{account.username} remains a {role_name}.')
            return redirect('accounts:admin_account_detail', pk=account.pk)
    return render(request, 'accounts/admin_account_detail.html', {
        'account': account, 'song_count': account.songs.count(),
        'role_form': role_form, 'can_change_role': can_change_role,
        'role_notice': role_notice,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def profile(request):
    form = ProfileForm(request.POST if request.method == 'POST' else None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error('email', 'That email was just taken. Please choose another.')
        else:
            messages.success(request, 'Your profile and practice preferences have been saved.')
            return redirect('accounts:profile')
    return render(request, 'accounts/profile.html', {'form': form})
