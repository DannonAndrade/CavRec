from django.db import migrations, models


def map_legacy_roles(apps, schema_editor):
    UserProfile = apps.get_model("core", "UserProfile")
    UserProfile.objects.filter(role="ciomember").update(role="basic")
    UserProfile.objects.filter(role="cioofficer").update(role="officer")
    UserProfile.objects.filter(role="ciopresident").update(role="officer")


def unmap_legacy_roles(apps, schema_editor):
    UserProfile = apps.get_model("core", "UserProfile")
    UserProfile.objects.filter(role="officer").update(role="cioofficer")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0006_teammembership_one_team_per_league"),
    ]

    operations = [
        migrations.RunPython(map_legacy_roles, unmap_legacy_roles),
        migrations.AlterField(
            model_name="userprofile",
            name="role",
            field=models.CharField(
                choices=[
                    ("basic", "Basic User"),
                    ("officer", "Officer"),
                    ("admin", "User Administrator"),
                ],
                default="basic",
                max_length=20,
            ),
        ),
    ]
