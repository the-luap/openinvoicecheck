"""Keep signed snapshots and user identities intact during the language upgrade."""

from django.db import migrations

from oic.legacy import ORIGINAL


def update_values(apps, schema_editor):
    for app, model, field, values in (
        (
            "auth",
            "Group",
            "name",
            ("Procurement", "Accounts Payable", "Reviewer", "Operations"),
        ),
        (
            "oic",
            "Source",
            "status",
            ("Queued", "Processing", "Visual check", "Imported", "Error"),
        ),
        ("oic", "Control", "result", ("open", "failed", "documented")),
        ("oic", "Case", "route", ("BLOCKED", "CLARIFY", "SECOND_REVIEW", "STANDARD")),
    ):
        objects = apps.get_model(app, model).objects.using(
            schema_editor.connection.alias
        )
        for value in values:
            objects.filter(**{field: ORIGINAL[value]}).update(**{field: value})


class Migration(migrations.Migration):
    dependencies = [
        ("oic", "0006_envelope"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(update_values)]
