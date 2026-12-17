from django.conf import settings
from django.contrib.auth.views import LogoutView
from django.urls import path
from django.views.i18n import set_language

from . import access, api, views

urlpatterns = [
    path("language/", set_language, name="set_language"),
    path("pilot/", views.pilot),
    path("checks/<uuid:pk>/<slug:task>/", views.external, name="external"),
    path("operations/<str:code>/", views.record_control),
    path("sample/", views.sample),
    path("", views.home, name="home"),
    path("login/", views.demo_login if settings.DEMO else access.oidc),
    path("logout/", LogoutView.as_view()),
    path("assets/<str:file>", views.asset),
    path("health/", views.health),
    path("cases/<uuid:pk>/", views.detail, name="case"),
    path("cases/<uuid:pk>/<slug:action>/", views.detail, name="action"),
    path("inbox/", views.imports, name="imports"),
    path("inbox/<uuid:pk>/", views.manual, name="manual"),
    path("document/<uuid:pk>/", views.original, name="original"),
    path("suppliers/", views.suppliers),
    path("operations/", views.operations),
    path("help/", views.help_page),
    path("v1/imports", api.API.as_view(), {"kind": "imports"}),
    path("v1/imports/<uuid:pk>", api.API.as_view(), {"kind": "imports"}),
    path("v1/cases/<uuid:pk>", api.API.as_view(), {"kind": "cases"}),
    path("v1/cases/<uuid:pk>/<slug:action>", api.API.as_view(), {"kind": "cases"}),
]
if not settings.DEMO:
    urlpatterns.append(path("oidc/callback/", access.oidc))
