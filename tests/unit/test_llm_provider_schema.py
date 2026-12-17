"""Structured-output schemas sent to the API close every object."""
from backend.llm_provider import _closed_objects, schema_to_json_schema
from backend.llm_types import Schema, Type


def test_every_object_in_a_response_schema_is_closed():
    schema = Schema(type=Type.OBJECT, properties={
        "a": Schema(type=Type.STRING),
        "b": Schema(type=Type.ARRAY, items=Schema(
            type=Type.OBJECT, properties={"c": Schema(type=Type.INTEGER)})),
    }, required=["a"])
    out = _closed_objects(schema_to_json_schema(schema))
    assert out["additionalProperties"] is False
    assert out["properties"]["b"]["items"]["additionalProperties"] is False
