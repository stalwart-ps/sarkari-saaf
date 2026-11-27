from __future__ import annotations

import re
from urllib.parse import urlparse


def validate_draft(value: object, schema: dict, *, draft_mode: bool = True) -> list[str]:
    """Validate against exported JSON Schema while allowing missing or null draft values."""
    issues: list[str] = []
    definitions = schema.get("$defs", {})

    def walk(item: object, rule: dict, path: str) -> None:
        if "$ref" in rule:
            ref = rule["$ref"].split("/")[-1]
            walk(item, definitions.get(ref, {}), path)
            return
        if item is None and draft_mode:
            return
        if "anyOf" in rule:
            alternatives = []
            for option in rule["anyOf"]:
                errors: list[str] = []
                check(item, option, path, errors)
                alternatives.append(errors)
            if not any(not errors for errors in alternatives):
                issues.append(f"{path}: does not match any allowed schema")
            return
        check(item, rule, path, issues)

    def check(item: object, rule: dict, path: str, output: list[str]) -> None:
        expected = rule.get("type")
        valid = {
            "object": isinstance(item, dict),
            "array": isinstance(item, list),
            "string": isinstance(item, str),
            "integer": isinstance(item, int) and not isinstance(item, bool),
            "number": isinstance(item, (int, float)) and not isinstance(item, bool),
            "boolean": isinstance(item, bool),
            "null": item is None,
        }
        if expected in valid and not valid[expected]:
            output.append(f"{path}: expected {expected}")
            return
        if "enum" in rule and item not in rule["enum"]:
            output.append(f"{path}: value {item!r} is outside the allowed enum")
        if isinstance(item, str):
            if len(item) < rule.get("minLength", 0):
                output.append(f"{path}: shorter than minLength {rule['minLength']}")
            if "pattern" in rule and not re.search(rule["pattern"], item):
                output.append(f"{path}: does not match pattern {rule['pattern']}")
            if rule.get("format") == "uri":
                parsed = urlparse(item)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    output.append(f"{path}: invalid URL")
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            if "minimum" in rule and item < rule["minimum"]:
                output.append(f"{path}: below minimum {rule['minimum']}")
            if "maximum" in rule and item > rule["maximum"]:
                output.append(f"{path}: above maximum {rule['maximum']}")
        if isinstance(item, list):
            if not draft_mode and len(item) < rule.get("minItems", 0):
                output.append(f"{path}: fewer than minItems {rule['minItems']}")
            child = rule.get("items", {})
            for index, part in enumerate(item):
                walk(part, child, f"{path}[{index}]")
        if isinstance(item, dict):
            properties = rule.get("properties", {})
            for required in rule.get("required", []):
                if required not in item and not draft_mode:
                    output.append(f"{path}.{required}: required field missing")
            for key, part in item.items():
                if key in properties:
                    walk(part, properties[key], f"{path}.{key}")
                elif rule.get("additionalProperties") is False:
                    output.append(f"{path}.{key}: additional property is not allowed")

    walk(value, schema, "$job")
    return issues
