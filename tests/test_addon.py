"""Tests for the standalone All-Fix SDK tooling."""

import contextlib
import hashlib
import io
import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from tools import allfix_addon as sdk


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def replace(files, name, change):
    item = json.loads(files[name])
    change(item)
    return {**files, name: json.dumps(item).encode()}


class AddonToolTests(unittest.TestCase):
    def test_packages_all_examples_and_template(self):
        with tempfile.TemporaryDirectory() as temporary:
            dirs = sorted(path for path in EXAMPLES.iterdir() if path.is_dir())
            dirs.extend(sorted(path for path in (ROOT / "templates").iterdir() if path.is_dir()))
            for directory in dirs:
                with self.subTest(directory=directory.name):
                    output = Path(temporary) / f"{directory.name}.zip"
                    sdk_version = json.loads((directory / "addon.json").read_bytes())["min_sdk_version"]
                    digest = sdk.write_package(directory, output, sdk_version)
                    self.assertEqual(digest, hashlib.sha256(output.read_bytes()).hexdigest())
                    self.assertEqual(sdk.read_zip(output), sdk.source_files(directory))
                    sdk.validate(sdk.read_zip(output), sdk_version)

    def test_init_build_pack_inspect_validate_and_test_commands(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            project = temp / "demo"
            first = temp / "build.zip"
            second = temp / "pack.zip"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(sdk.main(["init", str(project), "--id", "dev.demo", "--name", "Demo"]), 0)
                self.assertEqual(sdk.main(["validate", str(project), "--sdk", "1.6.0"]), 0)
                self.assertEqual(sdk.main(["build", str(project), "--out", str(first)]), 0)
                self.assertEqual(sdk.main(["pack", str(project), "--out", str(second)]), 0)
                self.assertEqual(sdk.main(["inspect", str(first)]), 0)
                self.assertEqual(sdk.main([
                    "test", str(EXAMPLES / "provedor"), "--cases", str(EXAMPLES / "provedor-casos.json")
                ]), 0)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertIn(hashlib.sha256(first.read_bytes()).hexdigest(), output.getvalue())
            self.assertIn("3 casos de resposta aprovados", output.getvalue())
            with self.assertRaises(FileExistsError):
                sdk.write_package(project, first, None)
            with self.assertRaises(sdk.ValidationError):
                sdk.write_package(project, project / "nested.zip", None)

    def test_rejects_older_sdk_for_modular_extension(self):
        with self.assertRaisesRegex(sdk.ValidationError, "incompat"):
            sdk.validate(sdk.source_files(EXAMPLES / "interface"), "1.5.69")

    def test_legacy_getall_stable_and_fixed_preview(self):
        rules = {"responses":[{"capability":"installation.recipe.remote", "match":{}, "result":{
            "repository":"brad38/GetAll-Addon", "ref":"main", "index_path":"index.json"
        }}]}
        manifest = {
            "manifest_version":1, "id":"allfix.install.universal", "name":"GetAll",
            "version":"1.0.0", "api_version":"1.0", "entrypoint":"responses.json",
            "capabilities":["installation.recipe.remote"], "permissions":[]
        }
        stable = {"addon.json":json.dumps(manifest).encode(), "responses.json":json.dumps(rules).encode()}
        sdk.validate(stable, "1.5.69")
        sdk.validate(stable, "1.6.0")
        preview = replace(stable, "addon.json", lambda item: item.update(id="allfix.install.universal.preview"))
        with self.assertRaisesRegex(sdk.ValidationError, "GetAll"):
            sdk.validate(preview)
        def set_preview(item):
            item["responses"][0]["result"].update(ref="1" * 40, catalog_ref="2" * 40)
        sdk.validate(replace(preview, "responses.json", set_preview), "1.6.0")

    def test_missing_permission_unknown_property_and_invalid_action(self):
        files = sdk.source_files(EXAMPLES / "interface")
        no_storage = replace(files, "addon.json", lambda item: item["permissions"].remove("storage.own"))
        unknown = replace(files, "extension.json", lambda item: item.update(html="<p>text</p>"))
        invalid_action = replace(files, "extension.json",
                                 lambda item: item["pages"][0]["cards"][0]["actions"].append("ausente"))
        for package in (no_storage, unknown, invalid_action):
            with self.subTest(package=package), self.assertRaises(sdk.ValidationError):
                sdk.validate(package)

    def test_event_gate_requires_toggle(self):
        files = sdk.source_files(EXAMPLES / "sfx")
        invalid = replace(files, "extension.json",
                          lambda item: item["subscriptions"][0].update(enabled_setting="ausente"))
        with self.assertRaisesRegex(sdk.ValidationError, "enabled_setting"):
            sdk.validate(invalid)

    def test_event_cannot_ask_user_to_download_or_read_form_fields(self):
        for example, event_action in (("traducao", "baixar-e-aplicar"), ("interface", "escolher")):
            files = sdk.source_files(EXAMPLES / example)
            files = replace(files, "addon.json", lambda item: item["permissions"].append("events.subscribe"))
            invalid = replace(files, "extension.json",
                              lambda item: item.update(subscriptions=[{"event":"app.started", "action":event_action}]))
            with self.subTest(example=example), self.assertRaisesRegex(sdk.ValidationError, "interativas"):
                sdk.validate(invalid)

    def test_provider_must_own_the_capability_and_match_consumer_contract(self):
        provider = sdk.source_files(EXAMPLES / "provedor")
        wrong_id = replace(provider, "extension.json", lambda item: item["provides"][0].update(id="dev.other.saudacao"))
        overlap = replace(provider, "addon.json", lambda item: item.update(id="exemplo"))
        consumer = sdk.source_files(EXAMPLES / "consumidor")
        wrong_version = replace(consumer, "extension.json",
                                lambda item: item["actions"][0]["steps"][0].update(version="2.0.0"))
        for package in (wrong_id, overlap, wrong_version):
            with self.subTest(package=package), self.assertRaises(sdk.ValidationError):
                sdk.validate(package)

    def test_field_binding_resolves_only_the_declared_type(self):
        files = sdk.source_files(EXAMPLES / "interface")
        invalid = replace(files, "extension.json",
                          lambda item: item["actions"][1]["fields"][0]["choices"].append("Outro"))
        with self.assertRaisesRegex(sdk.ValidationError, "incompat"):
            sdk.validate(invalid)

    def test_rejects_untrusted_resource_urls_and_hash_mismatch(self):
        files = sdk.source_files(EXAMPLES / "traducao")
        for url in ("http://example.org/file", "https://127.0.0.1/file", "https://example.org/file?key=secret",
                    "https://user@example.org/file", "https://example.org:8443/file"):
            invalid = replace(files, "extension.json",
                              lambda item: item["actions"][-1]["steps"][0].update(source=url))
            with self.subTest(url=url), self.assertRaisesRegex(sdk.ValidationError, "HTTPS"):
                sdk.validate(invalid)
        with self.assertRaisesRegex(sdk.ValidationError, "SHA-256"):
            sdk.validate({**files, "payload/preview.txt": b"Changed"})

    def test_rejects_invalid_audio_even_with_expected_hash(self):
        files = sdk.source_files(EXAMPLES / "sfx")
        wav = b"not a WAV"
        malformed = replace(files, "extension.json", lambda item: item["actions"][0]["steps"][0].update(
            sha256=hashlib.sha256(wav).hexdigest()))
        with self.assertRaisesRegex(sdk.ValidationError, "PCM"):
            sdk.validate({**malformed, "payload/complete.wav": wav})

    def test_rejects_zip_collisions_and_unsafe_entries(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            for case, entries in (
                ("duplicate", ("Asset.txt", "asset.txt")),
                ("collision", ("payload", "PAYLOAD/info.txt")),
                ("invalid", ("../private.txt",)),
                ("reserved", ("AUX.txt",)),
                ("backslash", ("payload/text.txt",)),
                ("directory", ("payload/",)),
            ):
                with self.subTest(case=case):
                    archive = temp / f"{case}.zip"
                    with ZipFile(archive, "x") as zipped:
                        for entry in entries:
                            zipped.writestr(entry, b"data")
                    if case == "backslash":
                        content = archive.read_bytes().replace(b"payload/text.txt", b"payload" + bytes([92]) + b"text.txt")
                        archive.write_bytes(content)
                    with self.assertRaises(sdk.ValidationError):
                        sdk.read_zip(archive)
            link = temp / "link.zip"
            with ZipFile(link, "x") as zipped:
                entry = ZipInfo("link.txt")
                entry.create_system = 3
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                zipped.writestr(entry, b"data")
            with self.assertRaisesRegex(sdk.ValidationError, "irregular"):
                sdk.read_zip(link)

    def test_rejects_zip_size_before_reading_payload(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / "limit.zip"
            with ZipFile(archive, "x") as zipped:
                zipped.writestr("big.txt", b"x" * 1024)
            with patch.object(sdk, "MAX_PACKAGE", 128), self.assertRaises(sdk.ValidationError):
                sdk.read_zip(archive)

    def test_rejects_repeated_keys_and_large_config_values(self):
        with self.assertRaisesRegex(sdk.ValidationError, "repetida"):
            sdk.json_object(b'{"type": "text", "type": "toggle"}', "duplicate")
        self.assertFalse(sdk.scalar(10 ** 500))
        self.assertFalse(sdk.field_value("text", None, "x" * 501))

    def test_schema_discriminators_match_cli(self):
        props = json.loads((ROOT / "schemas/addon-extension-v1.schema.json").read_bytes())["$defs"]
        variants = {variant["properties"]["kind"]["const"] for variant in props["step"]["oneOf"]}
        self.assertEqual(variants, set(sdk.STEPS) | {"service.invoke"})
        known_events = props["subscription"]["properties"]["event"]["anyOf"][0]["enum"]
        self.assertEqual(set(known_events), sdk.EVENTS | sdk.service_catalog()["events"].keys())


if __name__ == "__main__":
    unittest.main()
