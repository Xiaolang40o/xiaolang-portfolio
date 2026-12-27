#!/usr/bin/env python3
"""JSON Schema validator (subset) - stdlib only.

Supports: type (string/number/integer/boolean/object/array/null, or list),
enum, const, required, properties, additionalProperties (bool or schema),
items, minItems/maxItems, uniqueItems, minimum/maximum,
exclusiveMinimum/exclusiveMaximum, multipleOf,
minLength/maxLength, pattern, format (email/uri/date-time, basic checks),
minProperties/maxProperties, allOf/anyOf/oneOf/not, $ref (local #/$defs/ and
#/definitions/), default ignored. Errors carry JSON-pointer-like paths.
"""
import json, re, sys
from dataclasses import dataclass, field

@dataclass
class ValidationError:
    path: str
    message: str
    rule: str = ""
    def __str__(self):
        return f"{self.path or '$'}: {self.message}" + (f" [{self.rule}]" if self.rule else "")

def _type_of(v):
    if v is None: return "null"
    if isinstance(v, bool): return "boolean"
    if isinstance(v, int): return "integer"
    if isinstance(v, float): return "number"
    if isinstance(v, str): return "string"
    if isinstance(v, list): return "array"
    if isinstance(v, dict): return "object"
    return "unknown"

def _type_ok(v, t):
    actual = _type_of(v)
    if t == "number" and actual == "integer": return True
    return actual == t

_FORMATS = {
    "email": re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
    "uri": re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://\S+$"),
    "date-time": re.compile(r"^\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}:\d{2}"),
    "date": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "ipv4": re.compile(r"^((25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(25[0-5]|2[0-4]\d|1?\d?\d)$"),
}

class Validator:
    def __init__(self, root_schema):
        self.root = root_schema
        self.errors = []

    def validate(self, data):
        self.errors = []
        self._check(data, self.root, "$")
        return self.errors

    def _err(self, path, msg, rule=""):
        self.errors.append(ValidationError(path, msg, rule))

    def _resolve(self, schema):
        seen_refs = set()
        while isinstance(schema, dict) and "$ref" in schema:
            ref = schema["$ref"]
            if ref in seen_refs:
                raise ValueError(f"circular $ref: {ref}")
            seen_refs.add(ref)
            if not isinstance(ref, str) or not (ref == "#" or ref.startswith("#/")):
                raise ValueError(f"only local $ref supported: {ref}")
            node = self.root
            for part in ([] if ref == "#" else ref[2:].split("/")):
                key = part.replace("~1", "/").replace("~0", "~")
                if not isinstance(node, dict) or key not in node:
                    raise ValueError(f"unresolvable $ref: {ref}")
                node = node[key]
            merged = dict(node)
            merged.update({k: v for k, v in schema.items() if k != "$ref"})
            schema = merged
        return schema

    def _check(self, data, schema, path, _depth=0):
        if _depth > 200:
            self._err(path, "nesting too deep (possible circular schema/data)", "max-depth")
            return
        if isinstance(schema, bool):
            if not schema:
                self._err(path, "value not allowed (schema is false)", "false-schema")
            return
        schema = self._resolve(schema)
        _KNOWN = {"type","enum","const","required","properties","additionalProperties",
                  "items","minItems","maxItems","uniqueItems","minimum","maximum",
                  "exclusiveMinimum","exclusiveMaximum","multipleOf","minLength",
                  "maxLength","pattern","format","minProperties","maxProperties",
                  "allOf","anyOf","oneOf","not","$ref","$defs","definitions",
                  "title","description","default","examples","$schema","$id","$comment"}
        for kw in schema:
            if kw not in _KNOWN:
                self._err(path, f"unsupported keyword {kw!r} (not validated)", "unsupported-keyword")

        if "const" in schema and data != schema["const"]:
            self._err(path, f"must equal {schema['const']!r}, got {data!r}", "const")
        if "enum" in schema and not any(
                type(data) is type(e) and data == e or
                (isinstance(data, (int, float)) and isinstance(e, (int, float))
                 and not isinstance(data, bool) and not isinstance(e, bool) and data == e)
                for e in schema["enum"]):
            self._err(path, f"must be one of {schema['enum']!r}, got {data!r}", "enum")

        for sub in schema.get("allOf", []):
            self._check(data, sub, path, _depth + 1)
        if "anyOf" in schema:
            if not any(self._sub_ok(data, s, path) for s in schema["anyOf"]):
                self._err(path, "does not match any schema in anyOf", "anyOf")
        if "oneOf" in schema:
            n = sum(1 for s in schema["oneOf"] if self._sub_ok(data, s, path))
            if n != 1:
                self._err(path, f"must match exactly one schema in oneOf, matched {n}", "oneOf")
        if "not" in schema and self._sub_ok(data, schema["not"], path):
            self._err(path, "must not match schema in 'not'", "not")

        if "type" in schema:
            types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
            if not any(_type_ok(data, t) for t in types):
                self._err(path, f"expected type {'|'.join(types)}, got {_type_of(data)}", "type")
                return  # further checks would be noise

        if isinstance(data, (int, float)) and not isinstance(data, bool):
            if "minimum" in schema and data < schema["minimum"]:
                self._err(path, f"{data} < minimum {schema['minimum']}", "minimum")
            if "maximum" in schema and data > schema["maximum"]:
                self._err(path, f"{data} > maximum {schema['maximum']}", "maximum")
            if "exclusiveMinimum" in schema:
                em = schema["exclusiveMinimum"]
                if isinstance(em, (int, float)) and not isinstance(em, bool) and data <= em:
                    self._err(path, f"{data} <= exclusiveMinimum {em}", "exclusiveMinimum")
            if "exclusiveMaximum" in schema:
                em = schema["exclusiveMaximum"]
                if isinstance(em, (int, float)) and not isinstance(em, bool) and data >= em:
                    self._err(path, f"{data} >= exclusiveMaximum {em}", "exclusiveMaximum")
            if "multipleOf" in schema:
                m = schema["multipleOf"]
                if not isinstance(m, (int, float)) or isinstance(m, bool) or m == 0:
                    self._err(path, f"invalid multipleOf {m!r} in schema", "multipleOf")
                elif abs(data / m - round(data / m)) > 1e-9:
                    self._err(path, f"{data} is not a multiple of {m}", "multipleOf")

        if isinstance(data, str):
            if "minLength" in schema and len(data) < schema["minLength"]:
                self._err(path, f"length {len(data)} < minLength {schema['minLength']}", "minLength")
            if "maxLength" in schema and len(data) > schema["maxLength"]:
                self._err(path, f"length {len(data)} > maxLength {schema['maxLength']}", "maxLength")
            if "pattern" in schema:
                try:
                    matched = re.search(schema["pattern"], data)
                except (re.error, TypeError):
                    self._err(path, f"invalid pattern in schema: {schema['pattern']!r}", "pattern")
                else:
                    if not matched:
                        self._err(path, f"{data!r} does not match pattern {schema['pattern']!r}", "pattern")
            fmt = schema.get("format")
            if fmt in _FORMATS and not _FORMATS[fmt].match(data):
                self._err(path, f"{data!r} is not a valid {fmt}", "format")

        if isinstance(data, list):
            if "minItems" in schema and len(data) < schema["minItems"]:
                self._err(path, f"{len(data)} items < minItems {schema['minItems']}", "minItems")
            if "maxItems" in schema and len(data) > schema["maxItems"]:
                self._err(path, f"{len(data)} items > maxItems {schema['maxItems']}", "maxItems")
            if schema.get("uniqueItems"):
                seen = []
                for i, item in enumerate(data):
                    if item in seen:
                        self._err(f"{path}[{i}]", "duplicate item (uniqueItems)", "uniqueItems")
                    seen.append(item)
            if "items" in schema:
                for i, item in enumerate(data):
                    self._check(item, schema["items"], f"{path}[{i}]", _depth + 1)

        if isinstance(data, dict):
            for req in schema.get("required", []):
                if req not in data:
                    self._err(path, f"missing required property {req!r}", "required")
            if "minProperties" in schema and len(data) < schema["minProperties"]:
                self._err(path, f"{len(data)} properties < minProperties {schema['minProperties']}", "minProperties")
            if "maxProperties" in schema and len(data) > schema["maxProperties"]:
                self._err(path, f"{len(data)} properties > maxProperties {schema['maxProperties']}", "maxProperties")
            props = schema.get("properties", {})
            addl = schema.get("additionalProperties", True)
            for key, value in data.items():
                child = f"{path}.{key}" if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key) else f"{path}[{key!r}]"
                if key in props:
                    self._check(value, props[key], child, _depth + 1)
                elif addl is False:
                    self._err(child, f"additional property {key!r} not allowed", "additionalProperties")
                elif isinstance(addl, dict):
                    self._check(value, addl, child, _depth + 1)

    def _sub_ok(self, data, schema, path):
        saved = self.errors
        self.errors = []
        self._check(data, schema, path, 0)
        ok = not self.errors
        self.errors = saved
        return ok

def validate(data, schema):
    """Return list of ValidationError; empty means valid."""
    return Validator(schema).validate(data)

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 2:
        print("usage: schema_validator.py <schema.json> <data.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as f:
            schema = json.load(f)
        with open(argv[1], encoding="utf-8") as f:
            data = json.load(f)
        errors = validate(data, schema)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if errors:
        print(f"INVALID: {len(errors)} error(s)")
        for e in errors:
            print(f"  {e}")
        return 1
    print("VALID")
    return 0

if __name__ == "__main__":
    sys.exit(main())
