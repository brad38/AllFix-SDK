"""Generate the public JSON Schema from the exported UI host registry."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "schemas/ui-contract-v1.json"
SCHEMA = ROOT / "schemas/ui-document-v1.schema.json"
ID = "^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*$"
PATH = r"^(settings|state|collections|context|metadata|result|progress|event|item)(\.[A-Za-z][A-Za-z0-9_-]{0,99}){1,4}$"


def ref(name):
    return {"$ref": f"#/$defs/{name}"}


def record(props, required=(), **more):
    return {"type": "object", "additionalProperties": False, "properties": props, "required": list(required), **more}


def array(items, maximum, minimum=0):
    return {"type": "array", "maxItems": maximum, "minItems": minimum, "items": items}


def keyed(items, maximum):
    return {"type": "object", "maxProperties": maximum, "propertyNames": ref("key"), "additionalProperties": items}


def literal(kind):
    return {"const": kind}


def discriminate(key, variants):
    return {
        "type": "object",
        "required": [key],
        "properties": {key: {"enum": list(variants)}},
        "allOf": [{"if": {"properties": {key: literal(name)}, "required": [key]}, "then": shape}
                  for name, shape in variants.items()],
    }


def generate(catalog):
    limits = catalog["limits"]
    navigation = catalog["page_navigation"]
    defs = {
        "key": {"type": "string", "maxLength": 100, "pattern": ID, "not": {"enum": ["constructor", "prototype"]}},
        "text": {"type": "string", "maxLength": 500},
        "number": {"type": "number"},
        "boolean": {"type": "boolean"},
        "scalar": {"type": ["null", "boolean", "number", "string"], "maxLength": 500},
        "binding": record({"bind": {"type": "string", "pattern": PATH}, "format": ref("format"),
                           "fallback": ref("scalar")}, ("bind",)),
        "asset": record({
            "id": ref("key"),
            "path": {"type": "string", "pattern": r"^[A-Za-z0-9_()+ /.-]+\.png$", "maxLength": 240},
            "sha256": {"type": "string", "pattern": "^[0-9a-fA-F]{64}$"}
        }, ("id", "path", "sha256")),
        "conditionExpr": record({
            "path": {"type": "string", "pattern": PATH}, "op": ref("condition"), "value": ref("scalar")
        }, ("path", "op"), **{
            "if": {"properties": {"op": {"enum": ["truthy", "falsy"]}}},
            "then": {"not": {"required": ["value"]}},
            "else": {"required": ["value"]},
        }),
        "order": {"type": "integer", "minimum": -100, "maximum": 100},
        "choices": {**array({"type": "string", "minLength": 1, "maxLength": 120}, 24, 1), "uniqueItems": True},
        "columns": array(record({"key": ref("key"), "label": {"type": "string", "minLength": 1, "maxLength": 120}},
                                ("key", "label")), 8, 1),
        "collection": array(ref("item"), limits["items"]),
        "item": {"oneOf": [ref("scalar"), ref("itemRecord")]},
        "itemRecord": keyed({"oneOf": [ref("scalar"), ref("itemLeaf")]}, 16),
        "itemLeaf": keyed(ref("scalar"), 16),
    }
    defs.update({name: {"enum": variants} for name, variants in catalog["choices"].items()})
    defs["pageNavigation"] = record({
        "presentation": {"enum": navigation["presentations"]},
        "directional": ref("boolean"),
        "shortcuts": {
            "type": "object",
            "maxProperties": navigation["max_shortcuts"],
            "propertyNames": {"anyOf": [{"enum": navigation["shortcut_keys"]}, {
                "type": "string", "minLength": 1, "maxLength": 1, "pattern": navigation["shortcut_character_pattern"]
            }]},
            "additionalProperties": ref("key"),
        },
    })
    for kind, definition in catalog["components"].items():
        props = {}
        for name, expected in definition["properties"].items():
            props[name] = (
                {"oneOf": [ref(expected), ref("binding")]}
                if expected in {"text", "number", "boolean", "scalar", "collection"} else ref(expected)
            )
        details = {
            "id": ref("key"), "kind": literal(kind),
            "props": record(props, definition["required"]), "when": ref("conditionExpr"),
        }
        required = ["id", "kind"]
        if definition["required"]:
            required.append("props")
        if definition["children"] == "none":
            details["children"] = array(ref("node"), 0)
        elif definition["children"] == "tabs":
            details["children"] = array(ref("node.tab"), limits["children"], 1)
            required.append("children")
        elif definition["children"] == "menu":
            details["children"] = array({
                "allOf": [ref("node"), {"properties": {"kind": {"enum": ["button", "submenu", "divider", "text"]}}}]
            }, limits["children"])
        else:
            details["children"] = array(ref("node"), limits["children"], int(kind == "repeat"))
            if kind == "repeat":
                required.append("children")
        defs[f"node.{kind}"] = record(details, required)
    defs["node"] = discriminate("kind", {kind: ref(f"node.{kind}") for kind in catalog["components"]})
    defs["contribution"] = discriminate("point", {
        point:
            record({
                "id": ref("key"), "point": literal(point), "order": ref("order"),
                "title": {"type": "string", "minLength": 1, "maxLength": 120},
                **({"navigation": ref("pageNavigation")} if point == navigation["point"] else {}),
                "components": array({
                    "allOf": [ref("node"), {"properties": {"kind": {"enum": data["kinds"]}}}]
                }, limits["children"], 1),
            }, ["id", "point", "components", *(["title"] if point in {"app.navigation.items", "store.game.details.tabs"} else [])])
            for point, data in catalog["points"].items()
    })
    color = {"type": "string", "pattern": "^#[a-fA-F0-9]{6}$"}
    token_types = {"color": color, "dark_color": color, "radius": {"type": "integer", "minimum": 6, "maximum": 24},
                   "density": {"enum": ["compact", "comfortable"]}}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "All-Fix Interface Declarativa — ui.json v1",
        **record({
            "schema_version": literal(catalog["schema_version"]),
            "contributions": array(ref("contribution"), limits["contributions"]),
            "state": keyed(ref("scalar"), limits["state"]),
            "collections": keyed(ref("collection"), limits["collections"]),
            "assets": array(ref("asset"), limits["assets"]),
            "theme": record({
                "order": ref("order"),
                "tokens": record({name: token_types[kind] for name, kind in catalog["theme"].items()}, minProperties=1),
            }, ("tokens",)),
        }, ("schema_version", "contributions")),
        "$defs": defs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = json.dumps(generate(json.loads(REFERENCE.read_bytes())), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if SCHEMA.read_text(encoding="utf-8") != content:
            parser.error("O schema é diferente da exportação do catálogo.")
        return
    SCHEMA.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
