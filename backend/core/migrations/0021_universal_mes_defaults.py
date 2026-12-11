from django.db import migrations, models


def rename_finished_goods_group(apps, schema_editor):
    StockItem = apps.get_model("core", "StockItem")
    StockItem.objects.filter(group="popcorn").update(group="finished_goods")


def restore_finished_goods_group(apps, schema_editor):
    StockItem = apps.get_model("core", "StockItem")
    StockItem.objects.filter(group="finished_goods").update(group="popcorn")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0020_product_sets"),
    ]

    operations = [
        migrations.AddField(
            model_name="variant",
            name="unit_of_measure",
            field=models.CharField(default="g", max_length=16),
        ),
        migrations.AlterField(
            model_name="variant",
            name="packaging",
            field=models.CharField(blank=True, default="", max_length=160),
        ),
        migrations.AlterField(
            model_name="organization",
            name="name",
            field=models.CharField(default="Organizacja", max_length=80),
        ),
        migrations.AddField(
            model_name="organization",
            name="process_profile",
            field=models.CharField(default="order_make_pack_ship", max_length=40),
        ),
        migrations.RunPython(
            rename_finished_goods_group, restore_finished_goods_group
        ),
    ]
