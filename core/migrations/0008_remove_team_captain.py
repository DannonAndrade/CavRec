from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0007_simplify_userprofile_roles"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="team",
            name="captain",
        ),
    ]
