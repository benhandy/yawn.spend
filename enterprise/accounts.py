"""Local identity adapter. Only verified fictional addresses may join a team."""
import secrets
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth import login, views as auth
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import Audit, Invitation, Membership, Workspace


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


@require_http_methods(["GET", "POST"])
def signup(request):
    form = Address(request.POST if request.method == "POST" else None)
    if form.is_valid():
        address = form.cleaned_data["email"]
        if not User.objects.filter(username=address).exists():
            token = signing.dumps(address, salt="enterprise.registration")
            url = request.build_absolute_uri(f"/verify/{token}/")
            send_mail("Set up yawn.spend", f"Open within 15 minutes:\n{url}", None, [address])
        return redirect("/mail/")
    return render(request, "account.html", {"form": form, "title": "Create an account",
                                            "submit": "Prepare verification link"})


@require_http_methods(["GET", "POST"])
def verify(request, token):
    try:
        address = signing.loads(token, salt="enterprise.registration", max_age=900)
    except signing.BadSignature:
        messages.error(request, "That link has expired or is incomplete. Request a new link.")
        return redirect("/signup/")
    user = User(username=address, email=address)
    form = SetPasswordForm(user, request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save(commit=False)
        account, created = User.objects.get_or_create(
            username=address, defaults={"email": address, "password": user.password}
        )
        if created:
            login(request, account, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("/choose/")
        messages.info(request, "This account already exists. Sign in to continue.")
        return redirect("/login/")
    return render(request, "account.html", {"form": form, "title": "Choose your password",
                                            "detail": address, "submit": "Create account"})


def _pending():
    return Invitation.objects.filter(created__gt=timezone.now() - timedelta(days=7))


def _record(member, action):
    Audit.objects.create(workspace=member.workspace, actor=member.user, action=action)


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
    if form.is_valid():
        workspace = Workspace.objects.create(name=form.cleaned_data["name"])
        member = Membership.objects.create(workspace=workspace, user=user, role="owner")
        _record(member, "workspace.created")
    elif action == "join":
        token = request.POST.get("token", "")
        invitation = get_object_or_404(invitations, token=token)
        workspace = Workspace.objects.select_for_update().get(pk=invitation.workspace_id)
        get_object_or_404(_pending(), pk=invitation.pk, email=user.username, token=token).delete()
        member, created = Membership.objects.get_or_create(
            user=user, workspace=workspace, defaults={"role": "reviewer"}
        )
        if created:
            _record(member, "reviewer.joined")
    elif action == "open":
        member = get_object_or_404(memberships, pk=_identifier(request, "membership"))
    else:
        return render(request, "account_choose.html", {
            "form": form, "memberships": memberships, "invitations": invitations,
        })
    request.session["workspace"] = member.workspace_id
    return redirect("/")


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
    if not workspace_id:
        return redirect("/choose/")
    workspace = get_object_or_404(Workspace.objects.select_for_update(), pk=workspace_id)
    members = Membership.objects.filter(workspace=workspace).select_related("user")
    owner = get_object_or_404(members, user=request.user, role="owner", user__is_active=True)
    pending = _pending().filter(workspace=workspace)
    action = request.POST.get("action")
    form = Address(request.POST if action == "invite" else None)
    if request.method == "POST":
        if _identifier(request, "workspace") != workspace.pk:
            raise PermissionDenied
        if action == "invite":
            if form.is_valid():
                address = form.cleaned_data["email"]
                if members.filter(user__username=address).exists():
                    form.add_error("email", "This account already has access.")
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
                reviewer.delete()
                _record(owner, "reviewer.removed")
                return redirect("/team/")
            if reviewer.directory_id or not reviewer.user.is_active or request.POST.get("confirm") != "yes":
                raise PermissionDenied
            owner.role = "reviewer"
            owner.save(update_fields=["role"])
            reviewer.role = "owner"
            reviewer.save(update_fields=["role"])
            workspace.generation += 1
            workspace.save(update_fields=["generation"])
            _record(owner, "ownership.transferred")
            messages.success(request, "Ownership transferred. You now have read-only access.")
            return redirect("/")
        else:
            raise PermissionDenied
    return render(request, "account_team.html", {
        "business": workspace.name, "owner": True, "workspace": workspace,
        "reviewers": members.filter(role="reviewer"), "form": form, "pending": pending,
        "events": Audit.objects.filter(workspace=workspace).select_related("actor").order_by("-pk")[:50],
    })


def page(title, **options):
    return {"template_name": "account.html", "extra_context": {"title": title, **options}}


urlpatterns = [
    path("signup/", signup),
    path("verify/<str:token>/", verify),
    path("choose/", choose),
    path("team/", team),
    path("mail/", auth.PasswordResetDoneView.as_view(**page("Check the local mailbox", mail=True))),
    path("reset/", auth.PasswordResetView.as_view(
        **page("Recover access", submit="Prepare recovery link"),
        subject_template_name="account_subject.html", email_template_name="account_email.html", success_url="/mail/")),
    path("reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(
        **page("Reset your password", submit="Save password"),
        success_url="/login/"), name="password_reset_confirm"),
    path("password/", auth.PasswordChangeView.as_view(
        **page("Change your password", submit="Change password",
               detail="This signs out every other session for this account."),
        success_url="/choose/")),
]
