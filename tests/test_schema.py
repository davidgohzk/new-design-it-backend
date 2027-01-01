"""schema.yml is the API the frontend builds its types from, so it must match the code."""

import os
from pathlib import Path

from drf_spectacular.drainage import GENERATOR_STATS
from drf_spectacular.generators import SchemaGenerator
from drf_spectacular.renderers import OpenApiYamlRenderer
from drf_spectacular.validation import validate_schema

FILE = Path(__file__).parents[1] / "schema.yml"


def test_the_schema_file_is_up_to_date():
    GENERATOR_STATS.reset()
    schema = SchemaGenerator(urlconf="config.urls").get_schema(request=None, public=True)
    validate_schema(schema)
    assert not GENERATOR_STATS, "Some part of the API is not fully described; see the warnings above."
    current = OpenApiYamlRenderer().render(schema, renderer_context={}).decode()
    if os.environ.get("UPDATE_SCHEMA"):
        FILE.write_text(current, encoding="utf-8", newline="\n")
    saved = FILE.read_text(encoding="utf-8") if FILE.exists() else ""
    assert saved == current, "The API changed. Run `UPDATE_SCHEMA=1 pytest tests/test_schema.py` and commit schema.yml."
