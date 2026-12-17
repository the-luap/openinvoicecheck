import re
from urllib.parse import urlsplit

from .domain import must


def validate(config):
    schema = {
        "bank": {"key"},
        "erp": {"url", "token"},
        "mail": {"host", "user", "password"},
        "itp": {"verifier", "key", "buyer", "sellers"},
    }
    must(type(config) is dict and config.keys() <= schema.keys(), "Konfiguration")
    for section, values in config.items():
        must(type(values) is dict and values.keys() == schema[section], "Felder")
        for key, value in values.items():
            if key == "sellers":
                must(
                    type(value) is dict
                    and value
                    and all(
                        type(x) is dict
                        and set(x) == {"name", "key"}
                        and isinstance(x["name"], str)
                        and x["name"]
                        and re.fullmatch("[0-9a-f]{64}", x["key"])
                        for x in value.values()
                    ),
                    "Zuordnung",
                )
                continue
            must(type(value) is str and value.strip() and value.isprintable(), "Wert")
            if key in ("url", "verifier"):
                addr = urlsplit(value)
                must(
                    addr.scheme == "https"
                    and addr.hostname
                    and not addr.username
                    and not addr.password
                    and not addr.fragment
                    and not addr.query,
                    "HTTPS",
                )
            if key == "host":
                must(re.fullmatch(r"[a-zA-Z0-9.-]+", value), "Host")
        if section == "itp":
            must(re.fullmatch("[0-9a-f]{64}", values["key"]), "Schlüssel")
    return config
