from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0022_assignment_board"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="external_status",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="order",
            name="synced_status",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
    ]
