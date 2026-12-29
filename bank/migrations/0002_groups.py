from django.db import migrations


def seed(apps, schema_editor):
    stock = apps.get_model("bank", "Stock")
    for group in ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"):
        stock.objects.using(schema_editor.connection.alias).get_or_create(group=group)


class Migration(migrations.Migration):
    dependencies = [("bank", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
