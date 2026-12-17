"""Build the API description from the same field allowlists as the server."""

import json, os, sys
from pathlib import Path
import django

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "oic.settings")
django.setup()
from oic.api import ACTIONS
from oic.services import FIELDS
from oic.catalog import ACTIONS as TITLES, LABELS, BANK, COMPARE, JOURNAL

paths = {}
api = {
    "openapi": "3.1.0",
    "info": {"title": "OpenInvoCheck · Beobachtungsmodus", "version": "0.3.0"},
    "paths": paths,
    "components": {
        "securitySchemes": {
            "session": {"type": "apiKey", "in": "cookie", "name": "sessionid"}
        }
    },
    "security": [{"session": []}],
}


def parameter(name, location):
    return {
        "name": name,
        "in": location,
        "required": True,
        "schema": {"type": "string"},
    }


def add(path, method, title, body=None):
    params = [parameter("id", "path")] if "{id}" in path else []
    response = "202" if path == "/v1/imports" else "200"
    data = {
        "summary": title,
        "parameters": params,
        "responses": {
            response: {
                "description": "Lokale Beobachtung, keine Zahlungsfreigabe",
                "content": {"application/json": {"schema": {"type": "object"}}},
            },
            "403": {"description": "Zugriff oder CSRF-Prüfung fehlgeschlagen"},
            "404": {"description": "Eintrag fehlt"},
        },
    }
    fields = {
        "case_id": {"type": "string", "format": "uuid"},
        "version": {"type": "integer", "minimum": 1},
        "draft": {"type": "integer", "minimum": 1},
        "route": {"enum": ["SPERRE", "KLAERUNG", "VIER_AUGEN", "REGELPROZESS"]},
        "reasons": {"type": "array", "items": {"type": "string"}},
        "closed": {"type": "boolean"},
    }
    if path.startswith("/v1/imports"):
        fields = {
            "case_id": {"type": ["string", "null"], "format": "uuid"},
            "status": {"type": "string"},
        }
        fields.update(
            {"import_id": {"type": "string", "format": "uuid"}}
            if body
            else {"error": {"type": "string"}}
        )
    elif path.endswith("/reserve"):
        fields = {
            "reservation": {"type": "string", "format": "uuid"},
            "version": fields["version"],
            "mode": {"const": "observation"},
            "payment_authorized": {"const": False},
        }
    elif method == "get":
        fields.update(
            invoice={"type": "object"},
            payment={"type": "object"},
            expected={"type": ["object", "null"]},
            reviewed={"type": "boolean"},
            erp_current={
                "type": "boolean",
                "description": "Letzter Abruf erfolgreich und höchstens zehn Minuten alt oder kein automatischer Abruf konfiguriert.",
            },
            payment_authorized={"const": False},
        )
    data["responses"][response]["content"]["application/json"]["schema"].update(
        properties=fields, required=list(fields)
    )
    if path == "/v1/imports":
        data["responses"]["200"] = {
            **data["responses"][response],
            "description": "Wiederholung des Eingangs",
        }
    if body:
        params.extend(
            [parameter("X-CSRFToken", "header"), parameter("Idempotency-Key", "header")]
        )
        data["responses"].update(
            {
                "400": {"description": "Eingabe nicht zulässig"},
                "409": {"description": "Version oder Wiederholungsschlüssel prüfen"},
            }
        )
        data["requestBody"] = {"required": True, "content": body}
    paths.setdefault(path, {})[method] = data


add(
    "/v1/imports",
    "post",
    "Datei einreichen",
    {
        "multipart/form-data": {
            "schema": {
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
                "required": ["file"],
            }
        }
    },
)
add("/v1/imports/{id}", "get", "Importstatus abrufen")
add("/v1/cases/{id}", "get", "Akte und aktuelle Version abrufen")
for slug, key in {**ACTIONS, "reserve": "payment"}.items():
    props = {"version": {"type": "integer", "minimum": 1}}
    for field in sorted(FIELDS[key]):
        spec = {"type": "string", "description": LABELS[field]}
        if field == "result":
            spec["enum"] = list(BANK if key == "bank" else COMPARE)
        if field == "status":
            spec["enum"] = list(JOURNAL)
        props[field] = spec
    schema = {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }
    add(
        "/v1/cases/{id}/" + slug,
        "post",
        "Testreservierung · keine Zahlungsfreigabe"
        if slug == "reserve"
        else TITLES[key][0],
        {"application/json": {"schema": schema}},
    )
(root / "docs/openapi.json").write_text(
    json.dumps(api, ensure_ascii=False, indent=2) + "\n"
)
