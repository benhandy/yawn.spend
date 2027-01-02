"""Local identity adapter. Only verified fictional addresses may join a team."""
import hashlib
import secrets
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash, views as auth
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.contrib.auth.models import User
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from .entitlements import owner_limit, seat_limit
from .shared import registration_available
from .managed import confirmed
from .models import Audit, DirectoryWatermark, Invitation, Membership, Workspace


class Address(forms.Form):
    email = forms.EmailField(max_length=150, label="Fictional email address",
                             help_text="Use a test address such as alex@studio.test.")

    def clean_email(self):
        address = self.cleaned_data["email"].lower()
        if not address.isascii() or not address.endswith(".test"):
            raise forms.ValidationError("Use a fictional address ending in .test.")
        return address


class Business(forms.Form):
    name = forms.CharField(max_length=64, label="Business name")


def retired_username(address):
    # Stable across local signing-key rotation. Pseudonymous, not anonymous.
    return "closed-" + hashlib.sha256(address.encode()).hexdigest()


def _taken(address):
    return User.objects.filter(username__in=(address, retired_username(address))).exists()


class Recovery(auth.PasswordResetView):
    def form_valid(self, form):
        request = self.request
        request.session.pop("sample_token", None)
        return super().form_valid(form)


class PasswordOnly:
    def save(self, commit=True):
        # A concurrent reset must never write a stale active/profile flag back.
        user = super().save(commit=False)
        if commit:
            user.save(update_fields=["password"])
        return user


class ResetPassword(PasswordOnly, SetPasswordForm):
    pass


class ChangePassword(PasswordOnly, PasswordChangeForm):
    pass


def _paused(detail):
    return {"title": "Registration is paused", "detail": detail, "paused": True}


@require_http_methods(["GET", "POST"])
def signup(request):
    policy = getattr(settings, "ENROLLMENT", "open")
    invited = policy == "invited"
    if policy == "closed":
        return render(request, "account.html", _paused(
            "New accounts are closed. You can still sign in or recover an existing account."), status=503)
    if not registration_available(reserve=False):
        return render(request, "account.html", _paused(
            "All places are taken. Existing accounts can still sign in."), status=503)
    if request.method == "POST":
        request.session.pop("sample_token", None)
        if not invited and request.POST.getlist("action") == ["sample"]:
            address = f"owner-{secrets.token_hex(10)}@example.test"
            if not _taken(address):
                request.session["sample_token"] = signing.dumps(address, salt="enterprise.sample")
            return redirect("/mail/")
    form = Address(request.POST if request.method == "POST" else None)
    if form.is_valid():
        address = form.cleaned_data["email"]
        invitation = _pending().filter(email=address).order_by("-pk").first() if invited else None
        if not _taken(address) and (not invited or invitation):
            if invitation:
                token = signing.dumps([address, invitation.pk], salt="enterprise.invited")
            else:
                token = signing.dumps(address, salt="enterprise.registration")
            url = request.build_absolute_uri(f"/verify/{token}/")
            send_mail("Set up yawn.spend", f"Open within 15 minutes:\n{url}", None, [address])
        return redirect("/mail/")
    return render(request, "account.html", {
        "form": form, "title": "Join a workspace" if invited else "Create a free account",
        "invited": invited, "signup": True,
        "detail": ("Use the fictional address invited by your workspace owner." if invited else
                   "Start with an empty workspace. No card or real email needed."),
        "submit": "Prepare verification link",
    })


def _address_page(request, template, context, **kwargs):
    context["copy_nonce"] = secrets.token_urlsafe(24)
    response = render(request, template, context, **kwargs)
    response.progress_nonce = context["copy_nonce"]
    return response


@require_GET
def mailbox(request):
    context = {"title": "Check the local mailbox", "mail": True,
               "shared": getattr(settings, "SHARED_REHEARSAL", False)}
    token = request.session.get("sample_token")
    if token:
        try:
            address = signing.loads(token, salt="enterprise.sample", max_age=900)
        except signing.BadSignature:
            request.session.pop("sample_token")
            messages.error(request, "That link expired. Start again for a new address.")
            return redirect("/signup/")
        context.update(sample=address, token=token, title="Verify your address",
                       detail="Here’s a simulated message for this browser. No email was sent.")
        return _address_page(request, "account.html", context)
    return render(request, "account.html", context)


@require_http_methods(["GET", "POST"])
def verify(request, token):
    policy = getattr(settings, "ENROLLMENT", "open")
    if policy == "closed":
        return redirect("/signup/")
    sample = request.session.get("sample_token") == token
    invitation_id = None
    try:
        if policy == "invited":
            address, invitation_id = signing.loads(token, salt="enterprise.invited", max_age=900)
        else:
            salt = "enterprise.sample" if sample else "enterprise.registration"
            address = signing.loads(token, salt=salt, max_age=900)
    except signing.BadSignature:
        messages.error(request, "That link has expired or is incomplete. Request a new link.")
        return redirect("/signup/")
    user = User(username=address, email=address)
    form = SetPasswordForm(user, request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save(commit=False)
        request.session.pop("sample_token", None)
        with transaction.atomic():
            if invitation_id is not None and not _pending().select_for_update().filter(
                    pk=invitation_id, email=address).exists():
                messages.error(request, "The invitation is no longer current. Ask the owner to invite you again.")
                return redirect("/signup/")
            if not registration_available():
                return render(request, "account.html", _paused(
                    "All places are taken. Existing accounts can still sign in."), status=503)
            account, created = User.objects.get_or_create(
                username=address, defaults={"email": address, "password": user.password}
            )
            if created and User.objects.filter(username=retired_username(address)).exists():
                transaction.set_rollback(True)
                created = False
        if created:
            login(request, account, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("/choose/")
        messages.info(request, "This account already exists. Sign in to continue.")
        return redirect("/login/")
    return render(request, "account.html", {"form": form, "title": "Choose your password",
                                            "detail": address, "submit": "Create account"})


def _pending():
    return Invitation.objects.filter(created__gt=timezone.now() - timedelta(days=7))


def _record(member, action, *, subject=None):
    from .ops import audit
    audit(member, action, subject=subject)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def choose(request):
    user = request.user
    if request.POST.get("action") in ("create", "join"):
        user = get_object_or_404(User.objects.select_for_update(no_key=True), pk=user.pk, is_active=True)
    memberships = Membership.objects.filter(user=user).select_related("workspace")
    invitations = _pending().filter(email=user.username).select_related("workspace")
    action = request.POST.get("action")
    form = Business(request.POST if action == "create" else None)
    if form.is_valid() and (reason := owner_limit(user)):
        form.add_error(None, reason)
    if form.is_valid():
        workspace = Workspace.objects.create(name=form.cleaned_data["name"])
        member = Membership.objects.create(workspace=workspace, user=user, role="owner")
        _record(member, "workspace.created")
    elif action == "join":
        token = request.POST.get("token", "")
        invitation = get_object_or_404(invitations, token=token)
        workspace = Workspace.objects.select_for_update().get(pk=invitation.workspace_id)
        invitation = get_object_or_404(_pending(), pk=invitation.pk, email=user.username, token=token)
        if reason := seat_limit(workspace, user.username):
            messages.error(request, reason)
            return redirect("/choose/")
        invitation.delete()
        member, created = Membership.objects.get_or_create(
            user=user, workspace=workspace, defaults={"role": "reviewer", "can_export": False}
        )
        if created:
            _record(member, "reviewer.joined")
    elif action in ("open", "service") or "bill" in request.POST:
        member = get_object_or_404(memberships, pk=_identifier(request, "membership"))
        if request.session.get("identity"):
            _record(member, "workspace.entered")
        if "bill" in request.POST:
            from .portfolio import bill_target
            target = bill_target(member, _identifier(request, "bill"))
            request.session["workspace_seat"] = member.pk
            request.session["workspace"] = member.workspace_id
            return redirect(target)
    else:
        from .portfolio import overview
        accounts = overview(memberships, request.GET.get("page"))
        batch = accounts["batch"]
        scan = request.headers.get("X-Portfolio-Scan")
        if scan is not None:
            if request.method != "GET":
                raise PermissionDenied
            try:
                identity = signing.loads(scan, salt="account-scan", max_age=300)
            except signing.BadSignature:
                raise PermissionDenied from None
            if identity != [user.pk, batch.paginator.count] or len(batch) != len(accounts["memberships"]):
                raise PermissionDenied
            return JsonResponse(dict(page=batch.number, attention=accounts.get("attention", 0)))
        nonce = None
        if batch.has_other_pages():
            nonce = secrets.token_urlsafe(24)
            accounts.update(scan=signing.dumps([user.pk, batch.paginator.count], salt="account-scan"),
                            scan_nonce=nonce)
        response = render(request, "account_choose.html", dict(accounts, form=form, invitations=invitations))
        response.progress_nonce = nonce
        return response
    request.session["workspace_seat"] = member.pk
    request.session["workspace"] = member.workspace_id
    return redirect("/budget/close/" if action == "service" else "/")


def _identifier(request, field):
    try:
        value = int(request.POST.get(field, ""))
        if 0 < value < 2**63:
            return value
    except ValueError:
        pass
    raise PermissionDenied


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def team(request):
    workspace_id = request.session.get("workspace")
    seat_id = request.session.get("workspace_seat")
    if not workspace_id or not seat_id:
        return redirect("/choose/")
    action = request.POST.get("action")
    if action == "transfer":
        # Same lock order as join, directory sync and account closure.
        get_object_or_404(Membership, pk=seat_id, workspace_id=workspace_id, user=request.user, role="owner")
        target = get_object_or_404(Membership, workspace_id=workspace_id,
                                   pk=_identifier(request, "membership"), role="reviewer")
        recipient = get_object_or_404(User.objects.select_for_update(no_key=True),
                                      pk=target.user_id, is_active=True)
    workspace = get_object_or_404(Workspace.objects.select_for_update(), pk=workspace_id)
    members = Membership.objects.filter(workspace=workspace).select_related("user")
    owner = get_object_or_404(members, pk=seat_id, user=request.user, role="owner", user__is_active=True)
    pending = _pending().filter(workspace=workspace)
    form = Address(request.POST if action == "invite" else None)
    if getattr(settings, "MANAGED_IDENTITY", False):
        from .issuer import DIRECTORY
        addresses = list(DIRECTORY.values())
        candidates = addresses + [retired_username(a) for a in addresses]
        unavailable = set(User.objects.filter(is_active=False, username__in=candidates)
                          .values_list("username", flat=True))
        choices = [item for item in DIRECTORY.values()
                   if item != request.user.email and item not in unavailable
                   and retired_username(item) not in unavailable]
        form.fields["email"] = forms.ChoiceField(
            label="Fictional reviewer", choices=[("", "Choose an identity")] + [(a, a) for a in choices],
            help_text="Only these local identities can verify an invitation.")
    if request.method == "POST":
        if _identifier(request, "workspace") != workspace.pk:
            raise PermissionDenied
        if action == "invite":
            if form.is_valid():
                from pilot import store
                store._workspace(owner, write=True)
                address = form.cleaned_data["email"]
                if DirectoryWatermark.objects.filter(workspace=workspace, user__username=address).exists():
                    form.add_error("email", "This seat is managed by the directory. Reconcile access there.")
                elif members.filter(user__username=address).exists():
                    form.add_error("email", "This account already has access.")
                elif reason := seat_limit(workspace, address):
                    form.add_error("email", reason)
                else:
                    Invitation.objects.filter(workspace=workspace, email=address).delete()
                    Invitation.objects.create(workspace=workspace, email=address,
                                              token=secrets.token_hex(32))
                    _record(owner, "reviewer.invited")
                    messages.success(request, "Invitation ready in the reviewer’s workspace list.")
                    return redirect("/team/")
        elif action == "cancel":
            get_object_or_404(pending, pk=_identifier(request, "invitation")).delete()
            _record(owner, "invitation.cancelled")
            return redirect("/team/")
        elif action in ("remove", "transfer"):
            reviewer = get_object_or_404(members, pk=_identifier(request, "membership"),
                                         role="reviewer")
            if action == "remove":
                _record(owner, "reviewer.removed", subject=reviewer.pk)
                reviewer.delete()
                return redirect("/team/")
            if reviewer.directory_id or not reviewer.user.is_active or request.POST.get("confirm") != "yes":
                raise PermissionDenied
            if reviewer.user_id != recipient.pk:
                raise PermissionDenied
            if owner_limit(recipient):
                messages.error(request, "This reviewer already owns the maximum number of workspaces.")
                return redirect("/team/")
            # A former owner's local file must never feed the new owner's budget.
            from pilot import store
            from .models import DeliveryBox, UsageSource
            current = store._workspace(owner, write=True)
            deliveries = DeliveryBox.objects.filter(watch_id=current.pk).delete()[0]
            disconnected = UsageSource.objects.filter(workspace=current).delete()[0]
            if disconnected:
                _record(owner, "source.disconnected")
            owner.role, owner.can_export = "reviewer", False
            owner.save(update_fields=["role", "can_export"])
            reviewer.role = "owner"
            reviewer.save(update_fields=["role"])
            workspace.generation += 1
            workspace.save(update_fields=["generation"])
            _record(owner, "ownership.transferred", subject=reviewer.pk)
            notice = "Ownership transferred. You now have read-only access."
            if disconnected or deliveries:
                notice += " Ask the new owner to reconnect scheduled imports and alert delivery."
            messages.success(request, notice)
            return redirect("/")
        else:
            raise PermissionDenied
    from .administration import label
    events = Audit.objects.filter(workspace=workspace).select_related("actor").order_by("-pk")[:50]
    for event in events:
        event.label = label(event.action)
    return render(request, "account_team.html", {
        "business": workspace.name, "owner": True, "workspace": workspace,
        "reviewers": members.filter(role="reviewer"), "form": form, "pending": pending,
        "events": events,
    })


class Profile(forms.Form):
    first_name = forms.CharField(label="Fictional display name", required=False, max_length=60)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def account(request):
    user = get_object_or_404(User.objects.select_for_update(no_key=True), pk=request.user.pk, is_active=True)
    action = request.POST.get("action")
    form = Profile(request.POST if action == "profile" else None, initial={"first_name": user.first_name})
    error = ""
    if request.method == "POST":
        if action == "profile":
            if form.is_valid():
                user.first_name = form.cleaned_data["first_name"]
                user.save(update_fields=["first_name"])
                messages.success(request, "Display name saved.")
                return redirect("/account/")
        elif action == "revoke":
            password = request.POST.get("password", "")
            if confirmed(request, user, "sessions"):
                # A fresh encoded password invalidates the old Django session hashes.
                user.set_password(None if getattr(settings, "MANAGED_IDENTITY", False) else password)
                user.save(update_fields=["password"])
                update_session_auth_hash(request, user)
                messages.success(request, "Other sessions will be signed out on their next request.")
                return redirect("/account/")
            error = ("Verify your identity again to sign out other sessions."
                     if getattr(settings, "MANAGED_IDENTITY", False)
                     else "Enter your current password to sign out other sessions.")
        else:
            raise PermissionDenied
    return _address_page(request, "account_settings.html", {"form": form, "error": error},
                         status=422 if error or form.errors else 200)


@login_required
@require_GET
def account_export(request):
    user = get_object_or_404(User, pk=request.user.pk, is_active=True)
    seats = Membership.objects.filter(user=user).order_by("workspace_id")
    return JsonResponse({
        "schema": "yawn.account.v1", "address": user.username, "display_name": user.first_name,
        "created": user.date_joined, "exported_at": timezone.now(),
        "workspaces": [{"id": seat.workspace_id, "name": seat.workspace.name, "role": seat.role,
                        "brief_downloads": seat.role == "owner" or seat.can_export}
                       for seat in seats.select_related("workspace")],
    }, headers={"Content-Disposition": 'attachment; filename="account.json"'})


def page(title, **options):
    return {"template_name": "account.html", "extra_context": {"title": title, **options}}


urlpatterns = [
    path("account/", account),
    path("account/export/", account_export),
    path("signup/", signup),
    path("verify/<str:token>/", verify),
    path("choose/", choose),
    path("team/", team),
    path("mail/", mailbox),
    path("reset/", Recovery.as_view(
        **page("Recover access", submit="Prepare recovery link"),
        subject_template_name="account_subject.html", email_template_name="account_email.html", success_url="/mail/")),
    path("reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(
        form_class=ResetPassword,
        **page("Reset your password", submit="Save password"),
        success_url="/login/"), name="password_reset_confirm"),
    path("password/", auth.PasswordChangeView.as_view(
        form_class=ChangePassword,
        **page("Change your password", submit="Change password",
               detail="This signs out every other session for this account."),
        success_url="/choose/")),
]
