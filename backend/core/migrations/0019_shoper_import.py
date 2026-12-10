from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0018_archive_and_undo"),
    ]

    operations = [
        migrations.AddField(
            model_name="variant",
            name="shoper_product_id",
            field=models.CharField(blank=True, max_length=40, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="variant",
            name="shoper_stock_id",
            field=models.CharField(blank=True, max_length=40, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="order",
            name="source",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.AddField(
            model_name="order",
            name="external_id",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddIndex(
            model_name="order",
            index=models.Index(fields=["source", "external_id"], name="order_external_lookup"),
        ),
        migrations.AddConstraint(
            model_name="order",
            constraint=models.UniqueConstraint(
                condition=~Q(external_id=""),
                fields=("source", "external_id"),
                name="order_one_external_id",
            ),
        ),
    ]
