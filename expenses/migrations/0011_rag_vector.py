from django.db import migrations, models
from expenses.vector_field import PortableVectorField

def enable_vector(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("CREATE EXTENSION IF NOT EXISTS vector")

class Migration(migrations.Migration):
    dependencies = [("expenses", "0010_tailieurag_khoanchi_ai_confidence_and_more")]
    operations = [
        migrations.RunPython(enable_vector, migrations.RunPython.noop),
        migrations.AddField(model_name="doantailieu", name="embedding", field=PortableVectorField(dimensions=1536,null=True,blank=True,editable=False)),
        migrations.AddField(model_name="doantailieu", name="embedding_model", field=models.CharField(max_length=80,blank=True,default="",editable=False)),
    ]
