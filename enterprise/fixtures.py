"""Provision empty fictional workspaces once, with random local credentials."""
import json
import secrets
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.db import transaction
from .models import Workspace, Membership


@transaction.atomic
def provision(businesses=(("aster", "Aster Studio"), ("birch", "Birch Works"))):
    Session.objects.all().delete()
    if User.objects.exists():
        return
    passwords = {}
    for slug, name in businesses:
        business = Workspace.objects.create(name=name)
        for role in ("owner", "reviewer"):
            email = f"{role}@{slug}.test"
            passwords[email] = secrets.token_urlsafe(18)
            user = User.objects.create_user(email, email, passwords[email])
            Membership.objects.create(workspace=business, user=user, role=role)
    with (settings.STATE / "credentials.json").open("x") as file:
        json.dump(passwords, file, indent=2)
