"""Validate every exported schema and check the example documents against them."""

import json
from pathlib import Path

from jsonschema.exceptions import ValidationError
from jsonschema.validators import validator_for


def main():
    root = Path(__file__).resolve().parents[1]
    validators = {}
    for path in sorted((root / "schemas").glob("*.schema.json")):
        schema = json.loads(path.read_bytes())
        validator = validator_for(schema)
        validator.check_schema(schema)
        validators[path.name] = validator(schema)

    package_dirs = sorted(path for path in (root / "examples").iterdir() if path.is_dir())
    package_dirs.extend(sorted(path for path in (root / "templates").iterdir() if path.is_dir()))
    files = {
        "addon.json": "addon-manifest-v1.schema.json",
        "responses.json": "addon-responses-v1.schema.json",
        "extension.json": "addon-extension-v1.schema.json",
        "ui.json": "ui-document-v1.schema.json",
        "program.json": "program-v1.schema.json",
    }
    validated = 0
    for package in package_dirs:
        for file, schema_name in files.items():
            path = package / file
            if file in ("ui.json", "program.json") and not path.exists():
                continue
            try:
                validators[schema_name].validate(json.loads(path.read_bytes()))
            except ValidationError as error:
                raise RuntimeError(f"{path}: {error.message}") from error
            validated += 1
    print(f"{len(validators)} schemas and {validated} example documents validated")


if __name__ == "__main__":
    main()
