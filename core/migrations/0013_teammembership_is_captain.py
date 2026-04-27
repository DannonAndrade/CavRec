from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0012_display_name_team_conversation'),
    ]

    operations = [
        migrations.AddField(
            model_name='teammembership',
            name='is_captain',
            field=models.BooleanField(default=False),
        ),
    ]
