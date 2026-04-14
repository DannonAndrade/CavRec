# One TeamMembership per (user, league)

import django.db.models.deletion
from django.db import migrations, models
from collections import defaultdict


def forwards(apps, schema_editor):
    TeamMembership = apps.get_model("core", "TeamMembership")
    Team = apps.get_model("core", "Team")

    bucket = defaultdict(list)
    for m in TeamMembership.objects.all():
        team = Team.objects.get(pk=m.team_id)
        bucket[(m.user_id, team.league_id)].append(m.pk)

    for _key, pks in bucket.items():
        if len(pks) > 1:
            keep = min(pks)
            TeamMembership.objects.filter(pk__in=[p for p in pks if p != keep]).delete()

    for m in TeamMembership.objects.all():
        team = Team.objects.get(pk=m.team_id)
        m.league_id = team.league_id
        m.save(update_fields=["league"])


def backwards(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0005_league_team_teammembership_game"),
    ]

    operations = [
        migrations.AddField(
            model_name="teammembership",
            name="league",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="team_memberships",
                to="core.league",
            ),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.AlterField(
            model_name="teammembership",
            name="league",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="team_memberships",
                to="core.league",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="teammembership",
            unique_together=set(),
        ),
        migrations.AlterUniqueTogether(
            name="teammembership",
            unique_together={("user", "league")},
        ),
    ]
