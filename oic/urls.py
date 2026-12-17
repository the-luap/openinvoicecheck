from django.conf import settings
from django.contrib.auth.views import LogoutView
from django.urls import path

from . import access, api, views

urlpatterns = [
    path("pilot/", views.pilot),
    path("pruefen/<uuid:pk>/<slug:task>/", views.external, name="external"),
    path("betrieb/<str:code>/", views.record_control),
    path("vorlage/", views.sample),
    path("", views.home, name="home"),
    path("login/", views.demo_login if settings.DEMO else access.oidc),
    path("logout/", LogoutView.as_view()),
    path("assets/<str:file>", views.asset),
    path("health/", views.health),
    path("akten/<uuid:pk>/", views.detail, name="case"),
    path("akten/<uuid:pk>/<slug:action>/", views.detail, name="action"),
    path("eingang/", views.imports, name="imports"),
    path("eingang/<uuid:pk>/", views.manual, name="manual"),
    path("beleg/<uuid:pk>/", views.original, name="original"),
    path("lieferanten/", views.suppliers),
    path("betrieb/", views.operations),
    path("hilfe/", views.help_page),
    path("v1/imports", api.API.as_view(), {"kind": "imports"}),
    path("v1/imports/<uuid:pk>", api.API.as_view(), {"kind": "imports"}),
    path("v1/cases/<uuid:pk>", api.API.as_view(), {"kind": "cases"}),
    path("v1/cases/<uuid:pk>/<slug:action>", api.API.as_view(), {"kind": "cases"}),
]
if not settings.DEMO:
    urlpatterns.append(path("oidc/callback/", access.oidc))
