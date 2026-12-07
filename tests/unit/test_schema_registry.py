import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bugmaster_core.schema_registry import (
    SchemaRegistryError,
    _is_draft_2020_12,
    _normalize_runtime_schema,
    _schema_resources,
    get_schema_validator,
    validate_schema_registry,
)


_DRAFT = "https://json-schema.org/draft/2020-12/schema"


def _schema(schema_id="urn:bugmaster:test:schema:1.0"):
    return {
        "$schema": _DRAFT,
        "$id": schema_id,
        "type": "object",
        "required": ["schemaVersion"],
        "properties": {"schemaVersion": {"const": "1.0"}},
    }


class SchemaRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)

    def write_schema(self, filename, schema):
        (self.directory / filename).write_text(
            json.dumps(schema), encoding="utf-8"
        )

    def assert_registry_error(self, expected_code):
        with self.assertRaisesRegex(SchemaRegistryError, expected_code):
            validate_schema_registry(self.directory)

    def test_draft_checker_rejects_nonstring_and_malformed_uris(self):
        self.assertFalse(_is_draft_2020_12(None))
        self.assertFalse(_is_draft_2020_12("http://[::1"))

    def test_runtime_schema_normalizer_ignores_non_object_subschema(self):
        self.assertIsNone(_normalize_runtime_schema([], "https://example.test/root.json", None))

    def test_resource_checker_rejects_unsupported_embedded_dialect(self):
        resource = mock.Mock()
        resource.contents = {"$schema": "https://json-schema.org/draft/2019-09/schema"}
        resource.id.return_value = "https://example.test/legacy.json"
        resource.subresources.return_value = ()

        with self.assertRaisesRegex(SchemaRegistryError, "schema-draft-unsupported"):
            list(_schema_resources(resource, "https://example.test/root.json"))

    def test_effective_root_rejects_malformed_declared_id(self):
        resource = mock.Mock()
        resource.contents = {"$id": "http://[::1"}
        resource.id.return_value = "http://[::1"
        resource.subresources.return_value = ()

        with self.assertRaisesRegex(SchemaRegistryError, "schema-id-invalid"):
            list(
                _schema_resources(
                    resource,
                    "https://example.test/root.json",
                    root_base_is_effective=True,
                )
            )

    def test_repository_schema_registry_has_pinned_versions_and_closed_refs(self):
        validate_schema_registry()
        self.assertEqual(
            get_schema_validator("action.schema.json").schema["$id"],
            "urn:bugmaster:schema:action:1.0",
        )

    def test_local_cross_schema_reference_resolves_without_remote_fetch(self):
        child_id = "urn:bugmaster:test:child:1.0"
        child = _schema(child_id)
        child["$defs"] = {
            "state": {"type": "string", "enum": ["ok", "blocked"]}
        }
        root = _schema("urn:bugmaster:test:root:1.0")
        root["required"].append("state")
        root["properties"]["state"] = {
            "$ref": child_id + "#/$defs/state"
        }
        self.write_schema("child.schema.json", child)
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(validator.is_valid({"schemaVersion": "1.0", "state": "ok"}))
        self.assertFalse(
            validator.is_valid({"schemaVersion": "1.0", "state": "unknown"})
        )

    def test_uri_equivalent_cross_schema_reference_resolves_locally(self):
        child_id = "https://example.test/child.schema.json"
        child = _schema(child_id)
        root = _schema("https://example.test/root.schema.json")
        root["required"].append("child")
        root["properties"]["child"] = {
            "$ref": "HTTPS://EXAMPLE.TEST:443/child.schema.json"
        }
        self.write_schema("child.schema.json", child)
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {"schemaVersion": "1.0", "child": {"schemaVersion": "1.0"}}
            )
        )

    def test_uri_alias_preserves_relative_references_from_the_target(self):
        root = _schema("https://example.test/a.json")
        root["required"].append("branch")
        root["properties"]["branch"] = {
            "$ref": "HTTPS://EXAMPLE.TEST:443/b.json"
        }
        branch = _schema("https://example.test/b.json")
        branch["required"].append("child")
        branch["properties"]["child"] = {"$ref": "c.json"}
        child = _schema("https://example.test/c.json")
        child["required"].append("value")
        child["properties"]["value"] = {"const": "ok"}
        self.write_schema("a.schema.json", root)
        self.write_schema("b.schema.json", branch)
        self.write_schema("c.schema.json", child)

        validator = get_schema_validator("a.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "branch": {
                        "schemaVersion": "1.0",
                        "child": {"schemaVersion": "1.0", "value": "ok"},
                    },
                }
            )
        )

    def test_uri_alias_to_nested_resource_preserves_relative_reference_base(self):
        root = _schema("https://example.test/root.json")
        root["required"].append("payload")
        root["properties"]["payload"] = {
            "$ref": "HTTPS://EXAMPLE.TEST:443/sub/nested.json#node"
        }
        definitions = _schema("https://example.test/definitions.json")
        nested = _schema("https://example.test/sub/nested.json")
        nested["$anchor"] = "node"
        nested["required"].append("child")
        nested["properties"]["child"] = {"$ref": "child.json"}
        definitions["$defs"] = {"nested": nested}
        child = _schema("https://example.test/sub/child.json")
        child["required"].append("value")
        child["properties"]["value"] = {"const": "ok"}
        self.write_schema("root.schema.json", root)
        self.write_schema("definitions.schema.json", definitions)
        self.write_schema("child.schema.json", child)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {
                        "schemaVersion": "1.0",
                        "child": {"schemaVersion": "1.0", "value": "ok"},
                    },
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {
                        "schemaVersion": "1.0",
                        "child": {"schemaVersion": "1.0", "value": "invalid"},
                    },
                }
            )
        )

    def test_embedded_non_2020_dialect_is_rejected(self):
        root = _schema("https://example.test/root.json")
        root["properties"]["legacy"] = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "$id": "https://example.test/legacy.json",
            "type": "object",
            "dependencies": {
                "optional": ["unrelated"],
                "trigger": {"$ref": "https://unregistered.invalid/external"},
            },
        }
        self.write_schema("root.schema.json", root)

        with self.assertRaisesRegex(SchemaRegistryError, "schema-draft-unsupported"):
            validate_schema_registry(self.directory)

    def test_embedded_2020_dialect_empty_fragment_is_accepted(self):
        root = _schema("https://example.test/root.json")
        embedded = _schema("https://example.test/embedded.json")
        embedded["$schema"] += "#"
        root["properties"]["embedded"] = embedded
        self.write_schema("root.schema.json", root)

        validate_schema_registry(self.directory)

    def test_root_2020_dialect_empty_fragment_is_accepted(self):
        schema = _schema()
        schema["$schema"] += "#"
        self.write_schema("alias.schema.json", schema)

        validate_schema_registry(self.directory)

    def test_equivalent_2020_dialect_is_canonicalized_for_runtime_validator(self):
        schema = _schema("https://example.test/root.json")
        dialect_alias = "HTTPS://JSON-SCHEMA.ORG:443/draft/2020-12/schema"
        schema["$schema"] = dialect_alias
        schema["properties"]["nested"] = {
            "$schema": dialect_alias,
            "$id": "https://example.test/nested.json",
            "type": "string",
        }
        self.write_schema("root.schema.json", schema)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertEqual(
            validator.schema["$schema"],
            "https://json-schema.org/draft/2020-12/schema",
        )
        self.assertEqual(
            validator.schema["properties"]["nested"]["$schema"],
            "https://json-schema.org/draft/2020-12/schema",
        )
        self.assertTrue(
            validator.is_valid({"schemaVersion": "1.0", "nested": "ok"})
        )

    def test_references_to_dynamic_anchor_use_resolved_scope_base_uri(self):
        root = _schema("https://example.test/root.json")
        root["properties"]["payload"] = {"$ref": "a/a.json"}
        root["$defs"] = {
            "recursive": {
                "$id": "a/a.json",
                "$dynamicAnchor": "node",
                "type": "object",
                "properties": {
                    "value": {"$ref": "child.json"},
                },
            }
        }
        branch = _schema("https://example.test/b/b.json")
        branch["$dynamicAnchor"] = "node"
        child = _schema("https://example.test/a/child.json")
        child["required"].append("value")
        child["properties"]["value"] = {"const": "ok"}
        self.write_schema("root.schema.json", root)
        self.write_schema("branch.schema.json", branch)
        self.write_schema("child.schema.json", child)

        valid_instance = {
            "schemaVersion": "1.0",
            "payload": {
                "schemaVersion": "1.0",
                "value": {"schemaVersion": "1.0", "value": "ok"},
                "next": {
                    "schemaVersion": "1.0",
                    "value": {"schemaVersion": "1.0", "value": "ok"},
                },
            },
        }
        invalid_instance = {
            "schemaVersion": "1.0",
            "payload": {
                "schemaVersion": "1.0",
                "next": {
                    "schemaVersion": "1.0",
                    "value": {"schemaVersion": "1.0", "value": "bad"},
                },
            },
        }
        for keyword in ("$ref", "$dynamicRef"):
            with self.subTest(keyword=keyword):
                root["$defs"]["recursive"]["properties"]["next"] = {
                    keyword: "../b/b.json#node"
                }
                self.write_schema("root.schema.json", root)
                validator = get_schema_validator("root.schema.json", self.directory)

                self.assertEqual(
                    validator.schema["$defs"]["recursive"]["$id"],
                    "https://example.test/a/a.json",
                )
                self.assertTrue(validator.is_valid(valid_instance))
                self.assertFalse(validator.is_valid(invalid_instance))

    def test_dynamic_reference_without_anchor_keeps_alias_runtime_base(self):
        root = _schema("https://example.test/a.json")
        root["required"].append("branch")
        root["properties"]["branch"] = {
            "$dynamicRef": "HTTPS://EXAMPLE.TEST:443/b.json"
        }
        branch = _schema("https://example.test/b.json")
        branch["required"].append("child")
        branch["properties"]["child"] = {"$ref": "c.json"}
        child = _schema("https://example.test/c.json")
        child["required"].append("value")
        child["properties"]["value"] = {"const": "ok"}
        self.write_schema("root.schema.json", root)
        self.write_schema("branch.schema.json", branch)
        self.write_schema("child.schema.json", child)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "branch": {
                        "schemaVersion": "1.0",
                        "child": {"schemaVersion": "1.0", "value": "ok"},
                    },
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "branch": {
                        "schemaVersion": "1.0",
                        "child": {"schemaVersion": "1.0", "value": "bad"},
                    },
                }
            )
        )

    def test_conditional_subschema_relative_reference_uses_its_id_base(self):
        root = _schema("https://example.test/root.json")
        root["$defs"] = {
            "conditional_child": {
                "$id": "conditions/child.json",
                "properties": {"kind": {"const": "nested"}},
            },
            "parent_child": {
                "$id": "child.json",
                "properties": {"kind": {"const": "parent"}},
            },
        }
        root["properties"]["payload"] = {
            "if": {
                "$id": "conditions/selector.json",
                "$ref": "child.json",
            },
            "then": {"required": ["mustExist"]},
        }
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {"schemaVersion": "1.0", "payload": {"kind": "parent"}}
            )
        )
        self.assertFalse(
            validator.is_valid(
                {"schemaVersion": "1.0", "payload": {"kind": "nested"}}
            )
        )

    def test_dynamic_anchor_subschema_keeps_target_resource_base(self):
        target = _schema("https://example.test/a/a.json")
        target["$defs"] = {
            "node": {
                "$dynamicAnchor": "node",
                "properties": {"kind": {"$ref": "child.json"}},
            }
        }
        root = _schema("https://example.test/b/b.json")
        root["properties"]["payload"] = {
            "$dynamicRef": "https://example.test/a/a.json#node"
        }
        target_child = _schema("https://example.test/a/child.json")
        target_child["properties"]["kind"] = {"const": "target"}
        caller_child = _schema("https://example.test/b/child.json")
        caller_child["properties"]["kind"] = {"const": "caller"}
        self.write_schema("target.schema.json", target)
        self.write_schema("root.schema.json", root)
        self.write_schema("target-child.schema.json", target_child)
        self.write_schema("caller-child.schema.json", caller_child)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {
                        "kind": {"schemaVersion": "1.0", "kind": "target"}
                    },
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {
                        "kind": {"schemaVersion": "1.0", "kind": "caller"}
                    },
                }
            )
        )
    def test_root_schema_must_require_object_instances(self):
        schema = _schema()
        del schema["type"]
        self.write_schema("untyped.schema.json", schema)

        with self.assertRaisesRegex(SchemaRegistryError, "schema-root-type-invalid"):
            validate_schema_registry(self.directory)

    def test_empty_query_schema_id_is_rejected(self):
        root = _schema("https://example.test/root.json")
        child = _schema("https://example.test/child.json?")
        self.write_schema("root.schema.json", root)
        self.write_schema("child.schema.json", child)

        with self.assertRaisesRegex(SchemaRegistryError, "schema-id-invalid"):
            validate_schema_registry(self.directory)

    def test_empty_query_reference_does_not_resolve_absent_query_resource(self):
        root = _schema("https://example.test/root.json")
        root["properties"]["payload"] = {"$ref": "https://example.test/child.json?"}
        child = _schema("https://example.test/child.json")
        self.write_schema("root.schema.json", root)
        self.write_schema("child.schema.json", child)

        with self.assertRaisesRegex(SchemaRegistryError, "schema-reference-unresolved"):
            get_schema_validator("root.schema.json", self.directory)

    def test_ref_shaped_default_data_is_not_traversed_as_a_schema_reference(self):
        schema = _schema()
        schema["properties"]["payload"] = {
            "type": "object",
            "default": {"$ref": "https://schemas.invalid/data-only"},
        }
        self.write_schema("data-value.schema.json", schema)

        validator = get_schema_validator("data-value.schema.json", self.directory)

        self.assertTrue(validator.is_valid({"schemaVersion": "1.0"}))

    def test_pointer_reference_does_not_change_const_literal_schema_data(self):
        literal_schema = {
            "properties": {
                "child": {"$id": "nested.json", "type": "string"}
            }
        }
        root = _schema("https://example.test/root.json")
        root["$defs"] = {"literal": {"const": literal_schema}}
        root["properties"]["literal"] = {"$ref": "#/$defs/literal"}
        root["properties"]["referenced"] = {
            "$ref": "#/$defs/literal/const"
        }
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertEqual(
            validator.schema["$defs"]["literal"]["const"]["properties"]["child"]["$id"],
            "nested.json",
        )
        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "literal": literal_schema,
                    "referenced": {"child": "ok"},
                }
            )
        )

    def test_cross_schema_pointer_reference_does_not_change_const_dialect_literal(self):
        literal_schema = {
            "$schema": "HTTPS://JSON-SCHEMA.ORG:443/draft/2020-12/schema",
            "type": "object",
        }
        root = _schema("https://example.test/root.json")
        child = _schema("https://example.test/child.json")
        root["properties"]["entry"] = {"$ref": "child.json"}
        child["$defs"] = {"literal": {"const": literal_schema}}
        child["properties"]["literal"] = {"$ref": "#/$defs/literal"}
        child["properties"]["referenced"] = {
            "$ref": "#/$defs/literal/const"
        }
        self.write_schema("root.schema.json", root)
        self.write_schema("child.schema.json", child)

        validator = get_schema_validator("root.schema.json", self.directory)

        instance = {
            "schemaVersion": "1.0",
            "entry": {
                "schemaVersion": "1.0",
                "literal": literal_schema,
                "referenced": {},
            },
        }
        self.assertTrue(validator.is_valid(instance))

        instance["entry"]["literal"] = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
        }
        self.assertFalse(validator.is_valid(instance))

    def test_pointer_reference_to_schema_subresource_does_not_duplicate_nested_ids(self):
        root = _schema("https://example.test/root.json")
        root["$defs"] = {
            "wrapper": {
                "type": "object",
                "$defs": {
                    "nested": {"$id": "nested.json", "type": "string"}
                },
                "properties": {"value": {"$ref": "nested.json"}},
            }
        }
        root["properties"]["payload"] = {"$ref": "#/$defs/wrapper"}
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {"schemaVersion": "1.0", "payload": {"value": "ok"}}
            )
        )
        self.assertFalse(
            validator.is_valid(
                {"schemaVersion": "1.0", "payload": {"value": 1}}
            )
        )

    def test_overlapping_pointer_targets_reuse_copied_nested_resources(self):
        root = _schema("https://example.test/root.json")
        literal_schema = {
            "type": "object",
            "required": ["value"],
            "$defs": {
                "nested": {"$id": "nested.json", "type": "string"}
            },
            "properties": {"value": {"$ref": "nested.json"}},
        }
        root["$defs"] = {"holder": {"default": literal_schema}}
        root["properties"]["payload"] = {
            "$ref": "#/$defs/holder/default"
        }
        root["properties"]["direct"] = {
            "$ref": "#/$defs/holder/default/$defs/nested"
        }
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {"value": "ok"},
                    "direct": "ok",
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {"value": 1},
                    "direct": "ok",
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "payload": {"value": "ok"},
                    "direct": 1,
                }
            )
        )

    def test_equivalent_pointer_target_alias_reuses_data_target_copy(self):
        root = _schema("https://example.test/root.json")
        literal_schema = {
            "type": "object",
            "$defs": {
                "nested": {"$id": "sub/nested.json", "type": "string"}
            },
            "properties": {"value": {"$ref": "sub/nested.json"}},
        }
        root["$defs"] = {"holder": {"default": literal_schema}}
        root["properties"]["first"] = {
            "$ref": "#/$defs/holder/default"
        }
        root["properties"]["second"] = {
            "$ref": "HTTPS://EXAMPLE.TEST:443/root.json#/$defs/holder/default"
        }
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "first": {"value": "ok"},
                    "second": {"value": "ok"},
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "first": {"value": 1},
                    "second": {"value": "ok"},
                }
            )
        )

    def test_overlapping_pointer_targets_reuse_nested_data_resources(self):
        root = _schema("https://example.test/root.json")
        nested = {
            "type": "object",
            "required": ["tag"],
            "properties": {"tag": {"const": "nested"}},
            "$defs": {
                "inner": {"$id": "nested.json", "type": "string"}
            },
        }
        literal_schema = {
            "type": "object",
            "properties": {
                "nested": {
                    "type": "object",
                    "required": ["tag"],
                    "properties": {"tag": {"const": "nested"}},
                }
            },
            "$defs": {"nested": nested},
        }
        root["$defs"] = {"holder": {"default": literal_schema}}
        root["properties"]["first"] = {
            "$ref": "#/$defs/holder/default"
        }
        root["properties"]["second"] = {
            "$ref": "#/$defs/holder/default/$defs/nested"
        }
        self.write_schema("root.schema.json", root)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "first": {"nested": {"tag": "nested"}},
                    "second": {"tag": "nested"},
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "first": {"nested": {"tag": "wrong"}},
                    "second": {"tag": "nested"},
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "first": {"nested": {"tag": "nested"}},
                    "second": {"tag": "wrong"},
                }
            )
        )

    def test_nested_schema_id_resolves_its_relative_references(self):
        root = _schema("https://example.test/root.json")
        nested = {
            "$id": "sub/nested.json",
            "type": "object",
            "required": ["value"],
            "properties": {"value": {"$ref": "#/$defs/state"}},
            "$defs": {"state": {"$ref": "allowed.json"}},
        }
        root["required"].append("nested")
        root["properties"]["nested"] = {"$ref": "#/$defs/nested"}
        root["$defs"] = {"nested": nested}
        allowed = _schema("https://example.test/sub/allowed.json")
        allowed["required"].append("kind")
        allowed["properties"]["kind"] = {"const": "ok"}
        self.write_schema("root.schema.json", root)
        self.write_schema("allowed.schema.json", allowed)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "nested": {"value": {"schemaVersion": "1.0", "kind": "ok"}},
                }
            )
        )
        self.assertFalse(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "nested": {"value": {"schemaVersion": "1.0", "kind": "bad"}},
                }
            )
        )

    def test_relative_nested_id_is_not_applied_twice_during_registry_crawl(self):
        root = _schema("https://example.test/root.json")
        root["$defs"] = {
            "nested": {
                "$id": "a/n.json",
                "type": "object",
            }
        }
        root["properties"]["nested"] = {
            "$ref": "https://example.test/a/a/n.json"
        }
        self.write_schema("root.schema.json", root)

        self.assert_registry_error("schema-reference-unresolved")

    def test_reference_closure_uses_nested_id_after_json_pointer_resolution(self):
        root = _schema("https://example.test/root.json")
        root["$defs"] = {
            "nested": {
                "$id": "sub/n.json",
                "properties": {
                    "x": {"default": {"$ref": "allowed.json"}}
                },
            }
        }
        root["allOf"] = [
            {"$ref": "#/$defs/nested/properties/x/default"}
        ]
        root_level_allowed = _schema("https://example.test/allowed.json")
        self.write_schema("root.schema.json", root)
        self.write_schema("allowed.schema.json", root_level_allowed)

        self.assert_registry_error("schema-reference-unresolved")

    def test_referenced_default_id_does_not_change_pointer_runtime_base(self):
        root = _schema("https://example.test/root.json")
        root["properties"]["payload"] = {
            "default": {
                "$id": "sub/target.json",
                "$ref": "allowed.json",
            }
        }
        root["allOf"] = [
            {"$ref": "#/properties/payload/default"}
        ]
        subdirectory_target = _schema(
            "https://example.test/sub/allowed.json"
        )
        self.write_schema("root.schema.json", root)
        self.write_schema("subdirectory-target.schema.json", subdirectory_target)

        self.assert_registry_error("schema-reference-unresolved")

    def test_referenced_default_id_uses_pointer_runtime_base_for_nested_refs(self):
        root = _schema("https://example.test/root.json")
        root["properties"]["payload"] = {
            "default": {
                "$id": "sub/target.json",
                "$ref": "allowed.json",
            }
        }
        root["allOf"] = [
            {"$ref": "#/properties/payload/default"}
        ]
        root_level_target = _schema("https://example.test/allowed.json")
        root_level_target["required"].append("rootOnly")
        self.write_schema("root.schema.json", root)
        self.write_schema("root-level-target.schema.json", root_level_target)

        validator = get_schema_validator("root.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid({"schemaVersion": "1.0", "rootOnly": True})
        )
        self.assertFalse(validator.is_valid({"schemaVersion": "1.0"}))

    def test_referenced_default_registers_nested_local_schema_resources(self):
        root = _schema("https://example.test/root.json")
        root["properties"]["payload"] = {
            "default": {
                "$id": "https://example.test/target.json",
                "$defs": {
                    "nested": {
                        "$id": "sub/nested.json",
                        "type": "object",
                        "required": ["value"],
                        "properties": {"value": {"const": "ok"}},
                    }
                },
                "$ref": "sub/nested.json",
            }
        }
        root["allOf"] = [
            {"$ref": "#/properties/payload/default"}
        ]
        self.write_schema("referenced-default.schema.json", root)

        validator = get_schema_validator(
            "referenced-default.schema.json", self.directory
        )

        self.assertTrue(
            validator.is_valid({"schemaVersion": "1.0", "value": "ok"})
        )
        self.assertFalse(
            validator.is_valid({"schemaVersion": "1.0"})
        )

    def test_nested_schema_id_cannot_include_a_fragment(self):
        schema = _schema("https://example.test/root.json")
        schema["$defs"] = {
            "nested": {
                "$id": "nested.json#fragment",
                "type": "object",
            }
        }
        self.write_schema("fragmented-nested.schema.json", schema)

        self.assert_registry_error("schema-invalid")

    def test_nested_schema_id_cannot_include_an_empty_fragment(self):
        schema = _schema("https://example.test/root.json")
        schema["$defs"] = {
            "nested": {
                "$id": "nested.json#",
                "type": "object",
            }
        }
        self.write_schema("nested-empty-fragment.schema.json", schema)

        self.assert_registry_error("schema-id-invalid")

    def test_root_schema_id_cannot_include_an_empty_fragment(self):
        self.write_schema(
            "empty-fragment.schema.json",
            _schema("https://example.test/schema.json#"),
        )

        self.assert_registry_error("schema-id-invalid")

    def test_relative_nested_id_under_opaque_root_id_is_rejected(self):
        schema = _schema("urn:bugmaster:test:opaque-root:1.0")
        schema["$defs"] = {
            "nested": {
                "$id": "nested.json",
                "type": "object",
            }
        }
        self.write_schema("opaque-root.schema.json", schema)

        self.assert_registry_error("schema-id-invalid")

    def test_malformed_nested_id_is_rejected(self):
        schema = _schema("https://example.test/root.json")
        schema["$defs"] = {
            "nested": {
                "$id": "http://[::1",
                "type": "object",
            }
        }
        self.write_schema("malformed-nested-id.schema.json", schema)

        self.assert_registry_error("schema-invalid")

    def test_unresolved_local_pointer_is_rejected(self):
        schema = _schema()
        schema["properties"]["value"] = {"$ref": "#/$defs/missing"}
        self.write_schema("broken.schema.json", schema)

        self.assert_registry_error("schema-reference-unresolved")

    def test_reference_to_a_scalar_pointer_is_rejected(self):
        schema = _schema()
        schema["properties"]["value"] = {"type": "string"}
        schema["allOf"] = [{"$ref": "#/properties/value/type"}]
        self.write_schema("scalar-reference.schema.json", schema)

        self.assert_registry_error("schema-reference-target-invalid")

    def test_reference_to_an_invalid_schema_object_is_rejected(self):
        schema = _schema()
        schema["properties"]["value"] = {
            "type": "object",
            "default": {"type": "not-a-schema-type"},
        }
        schema["allOf"] = [{"$ref": "#/properties/value/default"}]
        self.write_schema("invalid-schema-reference.schema.json", schema)

        self.assert_registry_error("schema-reference-target-invalid")

    def test_reference_closure_checks_refs_inside_the_referenced_target(self):
        schema = _schema("https://example.test/root.json")
        schema["properties"]["payload"] = {
            "type": "object",
            "default": {"$ref": "https://unregistered.invalid/external"},
        }
        schema["allOf"] = [{"$ref": "#/properties/payload/default"}]
        self.write_schema("target-with-external-ref.schema.json", schema)

        self.assert_registry_error("schema-reference-unresolved")

    def test_referenced_target_relative_id_under_opaque_root_is_rejected(self):
        schema = _schema("urn:bugmaster:test:opaque-root:1.0")
        schema["properties"]["payload"] = {
            "default": {
                "$id": "nested.json",
                "type": "object",
            }
        }
        schema["allOf"] = [{"$ref": "#/properties/payload/default"}]
        self.write_schema("referenced-relative-id.schema.json", schema)

        self.assert_registry_error("schema-id-invalid")

    def test_referenced_target_with_malformed_id_is_rejected(self):
        schema = _schema("https://example.test/root.json")
        schema["properties"]["payload"] = {
            "default": {
                "$id": "http://[::1",
                "type": "object",
            }
        }
        schema["allOf"] = [{"$ref": "#/properties/payload/default"}]
        self.write_schema("referenced-malformed-id.schema.json", schema)

        self.assert_registry_error("schema-reference-target-invalid")

    def test_recursive_reference_closure_terminates(self):
        schema = _schema("https://example.test/recursive.json")
        schema["$defs"] = {
            "node": {
                "type": "object",
                "properties": {"next": {"$ref": "#/$defs/node"}},
            }
        }
        schema["properties"]["tree"] = {"$ref": "#/$defs/node"}
        self.write_schema("recursive.schema.json", schema)

        validator = get_schema_validator("recursive.schema.json", self.directory)

        self.assertTrue(
            validator.is_valid(
                {
                    "schemaVersion": "1.0",
                    "tree": {"next": {"next": {}}},
                }
            )
        )

    def test_reference_to_a_boolean_schema_is_valid(self):
        schema = _schema()
        schema["$defs"] = {"never": False}
        schema["properties"]["value"] = {"$ref": "#/$defs/never"}
        self.write_schema("boolean-schema-reference.schema.json", schema)

        validator = get_schema_validator(
            "boolean-schema-reference.schema.json", self.directory
        )

        self.assertTrue(validator.is_valid({"schemaVersion": "1.0"}))
        self.assertFalse(
            validator.is_valid({"schemaVersion": "1.0", "value": "x"})
        )

    def test_unregistered_external_reference_is_rejected(self):
        schema = _schema()
        schema["properties"]["value"] = {
            "$ref": "https://schemas.invalid/unregistered.json"
        }
        self.write_schema("remote.schema.json", schema)

        self.assert_registry_error("schema-reference-unresolved")

    def test_malformed_reference_uri_is_reported_as_registry_error(self):
        schema = _schema("https://example.test/root.json")
        schema["properties"]["value"] = {"$ref": "https://[::1"}
        self.write_schema("malformed-reference.schema.json", schema)

        from jsonschema import Draft202012Validator

        with mock.patch.object(Draft202012Validator, "FORMAT_CHECKER", None):
            self.assert_registry_error("schema-reference-unresolved")

    def test_unregistered_dynamic_reference_is_rejected(self):
        schema = _schema()
        schema["properties"]["value"] = {
            "$dynamicRef": "https://schemas.invalid/dynamic#target"
        }
        self.write_schema("dynamic.schema.json", schema)

        self.assert_registry_error("schema-reference-unresolved")

    def test_duplicate_schema_ids_are_rejected(self):
        self.write_schema("first.schema.json", _schema("urn:duplicate:1.0"))
        self.write_schema("second.schema.json", _schema("urn:duplicate:1.0"))

        self.assert_registry_error("schema-id-duplicate")

        self.directory.joinpath("first.schema.json").unlink()
        self.directory.joinpath("second.schema.json").unlink()
        root = _schema("https://example.test/root.json")
        root["$defs"] = {
            "nested": {
                "$id": "https://EXAMPLE.TEST/shared.json",
                "type": "string",
            }
        }
        self.write_schema("root.schema.json", root)
        self.write_schema(
            "shared.schema.json", _schema("https://example.test/shared.json")
        )
        self.assert_registry_error("schema-id-duplicate")

    def test_uri_equivalent_root_schema_ids_are_rejected(self):
        self.write_schema(
            "first.schema.json", _schema("https://example.test/shared.json")
        )
        self.write_schema(
            "second.schema.json", _schema("HTTPS://EXAMPLE.TEST:443/shared.json")
        )

        self.assert_registry_error("schema-id-duplicate")

    def test_uri_equivalent_ipv6_ids_ignore_host_case_and_default_port(self):
        self.write_schema(
            "first.schema.json", _schema("https://[2001:DB8::1]:443/shared.json")
        )
        self.write_schema(
            "second.schema.json", _schema("HTTPS://[2001:db8::1]/shared.json")
        )

        self.assert_registry_error("schema-id-duplicate")

    def test_distinct_nondefault_ports_are_preserved(self):
        self.write_schema(
            "default-port.schema.json", _schema("https://example.test/shared.json")
        )
        self.write_schema(
            "custom-port.schema.json",
            _schema("https://example.test:8443/shared.json"),
        )

        validate_schema_registry(self.directory)

    def test_out_of_range_port_is_rejected(self):
        self.write_schema(
            "invalid-port.schema.json",
            _schema("https://example.test:70000/schema.json"),
        )

        self.assert_registry_error("schema-id-invalid")

    def test_schema_requires_an_id_and_supported_draft(self):
        missing_id = _schema()
        del missing_id["$id"]
        self.write_schema("missing-id.schema.json", missing_id)
        self.assert_registry_error("schema-id-invalid")

        self.directory.joinpath("missing-id.schema.json").unlink()
        relative_id = _schema("relative/schema.json")
        self.write_schema("relative-id.schema.json", relative_id)
        self.assert_registry_error("schema-id-invalid")

        self.directory.joinpath("relative-id.schema.json").unlink()
        fragmented_id = _schema("https://example.test/schema.json#fragment")
        self.write_schema("fragment-id.schema.json", fragmented_id)
        self.assert_registry_error("schema-id-invalid")

        self.directory.joinpath("fragment-id.schema.json").unlink()
        malformed_id = _schema("http://[::1")
        self.write_schema("malformed-id.schema.json", malformed_id)
        self.assert_registry_error("schema-id-invalid")

        self.directory.joinpath("malformed-id.schema.json").unlink()
        unsupported_draft = _schema()
        unsupported_draft["$schema"] = "https://json-schema.org/draft/2019-09/schema"
        self.write_schema("unsupported-draft.schema.json", unsupported_draft)
        self.assert_registry_error("schema-draft-unsupported")

    def test_schema_document_must_be_a_json_object(self):
        self.write_schema("not-an-object.schema.json", [])
        self.assert_registry_error("schema-object-invalid")

    def test_schema_version_must_be_required_and_pinned_to_major_minor(self):
        for index, version_schema, required in (
            (1, {"const": "1"}, ["schemaVersion"]),
            (2, {"type": "string"}, ["schemaVersion"]),
            (3, {"const": "1.0"}, []),
        ):
            with self.subTest(index=index):
                self.directory.joinpath("invalid.schema.json").unlink(missing_ok=True)
                schema = _schema()
                schema["properties"]["schemaVersion"] = version_schema
                schema["required"] = required
                self.write_schema("invalid.schema.json", schema)
                self.assert_registry_error("schema-version-invalid")

    def test_invalid_json_schema_definition_is_rejected(self):
        schema = _schema()
        schema["type"] = "not-a-json-schema-type"
        self.write_schema("invalid.schema.json", schema)

        self.assert_registry_error("schema-invalid")

    def test_missing_schema_validator_dependency_is_reported(self):
        self.write_schema("valid.schema.json", _schema())
        with mock.patch.dict(sys.modules, {"jsonschema": None}):
            self.assert_registry_error("schema-validator-dependency-missing")

    def test_invalid_local_resource_registration_is_reported(self):
        self.write_schema("valid.schema.json", _schema())
        with mock.patch(
            "referencing.Resource.from_contents",
            side_effect=ValueError("unsupported resource"),
        ):
            self.assert_registry_error("schema-resource-invalid")

    def test_nested_resource_registration_failure_is_reported(self):
        from referencing import Registry

        schema = _schema("https://example.test/root.json")
        schema["$defs"] = {
            "nested": {
                "$id": "nested.json",
                "type": "object",
            }
        }
        self.write_schema("nested.schema.json", schema)
        original_with_resource = Registry.with_resource

        def fail_nested_resource(registry, uri, resource):
            if uri.endswith("/nested.json"):
                raise ValueError("nested resource registration failed")
            return original_with_resource(registry, uri, resource)

        with mock.patch.object(
            Registry, "with_resource", new=fail_nested_resource
        ):
            self.assert_registry_error("schema-resource-invalid")

    def test_invalid_json_and_empty_directories_are_rejected(self):
        self.directory.joinpath("bad.schema.json").write_text("{", encoding="utf-8")
        self.assert_registry_error("schema-json-invalid")

        self.directory.joinpath("bad.schema.json").unlink()
        self.assert_registry_error("schema-bundle-empty")

    def test_unknown_schema_name_is_rejected(self):
        self.write_schema("known.schema.json", _schema())

        with self.assertRaisesRegex(SchemaRegistryError, "schema-not-found"):
            get_schema_validator("missing.schema.json", self.directory)


if __name__ == "__main__":
    unittest.main()
