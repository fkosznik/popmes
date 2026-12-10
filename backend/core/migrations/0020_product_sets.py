from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0019_shoper_import"),
    ]

    operations = [
        migrations.CreateModel(
            name="SetLine",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("quantity", models.PositiveIntegerField()),
                (
                    "component",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="used_in_sets",
                        to="core.variant",
                    ),
                ),
                (
                    "variant",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="set_lines",
                        to="core.variant",
                    ),
                ),
            ],
        ),
        migrations.AddField(
            model_name="item",
            name="assembly",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="components",
                to="core.item",
            ),
        ),
        migrations.AddConstraint(
            model_name="setline",
            constraint=models.UniqueConstraint(
                fields=("variant", "component"), name="one_component_per_set"
            ),
        ),
        migrations.AddConstraint(
            model_name="setline",
            constraint=models.CheckConstraint(
                condition=models.Q(("quantity__gt", 0)), name="set_line_positive"
            ),
        ),
    ]
