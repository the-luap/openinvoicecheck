import hashlib

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.utils.translation import gettext

ROLES = ("Procurement", "Accounts Payable", "Reviewer", "Operations")
FINANCE = ROLES[:3]


def require(user, *allowed):
    if (
        not user.is_active
        or not user.is_authenticated
        or not user.groups.filter(name__in=allowed).exists()
    ):
        raise PermissionDenied


def context(request):
    roles = (
        set(request.user.groups.values_list("name", flat=True))
        if request.user.is_authenticated
        else set()
    )
    return dict(
        demo=settings.DEMO,
        buyer=settings.BUYER,
        finance=bool(roles.intersection(FINANCE)),
        ops="Operations" in roles,
        book="Accounts Payable" in roles,
        shop="Procurement" in roles,
        reviewer="Reviewer" in roles,
        roles=sorted(roles),
    )


def headers(get_response):
    def middleware(request):
        response = get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response["Cache-Control"] = "private, no-store"
        return response

    return middleware


def oidc(request):
    from authlib.integrations.django_client import OAuth

    client = OAuth().register(
        "oic",
        client_id=settings.OIDC_ID,
        client_secret=settings.OIDC_SECRET,
        server_metadata_url=settings.OIDC_ISSUER + "/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid profile groups",
            "code_challenge_method": "S256",
        },
    )
    try:
        if request.path == "/login/":
            return client.authorize_redirect(
                request, "https://" + settings.HOST + "/oidc/callback/"
            )
        token = client.authorize_access_token(request)
        if not token.get("id_token"):
            raise PermissionDenied
        claims = token["userinfo"]
        if (
            claims["iss"] != settings.OIDC_ISSUER
            or not isinstance(claims["sub"], str)
            or not claims["sub"].strip()
            or not isinstance(claims["amr"], list)
            or "mfa" not in claims["amr"]
            or not isinstance(claims["groups"], list)
        ):
            raise PermissionDenied
        roles = [r for r in ROLES if "OIC-" + r in claims["groups"]]
        identity = hashlib.sha256(
            (settings.OIDC_ISSUER + "|" + claims["sub"]).encode()
        ).hexdigest()
    except Exception:
        logout(request)
        return HttpResponseForbidden(gettext("Sign-in failed. Check B03."))
    with transaction.atomic():
        user, _ = User.objects.get_or_create(username="idp-" + identity)
        if user.has_usable_password():
            user.set_unusable_password()
            user.save()
        user.groups.set([Group.objects.get_or_create(name=r)[0] for r in roles])
    if not roles or not user.is_active:
        logout(request)
        raise PermissionDenied
    login(request, user)
    return redirect("/")
