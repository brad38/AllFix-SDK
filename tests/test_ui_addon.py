"""Compatibility and rejection cases for advanced UI addon packages."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools import allfix_addon as sdk
from tools import generate_ui_schema as generator

ROOT = Path(__file__).resolve().parents[1]


def package(name="painel-generico"):
    return sdk.source_files(ROOT / "examples" / name)


def adjust(files, filename, change):
    payload = json.loads(files[filename])
    change(payload)
    return {**files, filename: json.dumps(payload, ensure_ascii=False).encode()}


def view(files, change):
    return adjust(files, "ui.json", change)


class UiAddonTests(unittest.TestCase):
    def test_fullscreen_page_and_key_bindings(self):
        files = package("tela-grande")
        sdk.validate(files, "1.9.0")
        with self.assertRaises(sdk.ValidationError):
            sdk.validate(files, "1.8.0")
        with self.assertRaisesRegex(sdk.ValidationError, "SDK 1.9.0"):
            sdk.validate(adjust(files, "addon.json", lambda m: m.update(min_sdk_version="1.8.0")), "1.9.0")
        for changes in ({"shortcuts": {"Escape": "preferencias"}},
                        {"shortcuts": {"1": "painel-preferencias"}},
                        {"shortcuts": {"1": "outro-addon"}}, {"directional": "true"}):
            with self.subTest(changes=changes), self.assertRaises(sdk.ValidationError):
                sdk.validate(view(files, lambda d: d["contributions"][0]["navigation"].update(changes)), "1.9.0")

    def test_init_and_pack_advance_without_altering_legacy_default(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            temp = Path(tmp)
            legacy = temp / "legacy"
            advanced = temp / "advanced"
            sdk.initialize(legacy, "dev.legacy", "Legado")
            self.assertNotIn("ui.json", sdk.source_files(legacy))
            sdk.validate(sdk.source_files(legacy), "1.6.0")
            self.assertEqual(sdk.main(["init", str(advanced), "--id", "dev.addon", "--name", "Novo addon",
                                       "--advanced", "--theme"]), 0)
            files = sdk.source_files(advanced)
            sdk.validate(files, "1.7.0")
            with self.assertRaisesRegex(sdk.ValidationError, "incompatível"):
                sdk.validate(files, "1.6.0")
            zipped = temp / "package.zip"
            sdk.write_package(advanced, zipped, "1.7.0")
            self.assertEqual(files, sdk.read_zip(zipped))

    def test_registry_cli_schema_and_event_sets_match(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(sdk.main(["points"]), 0)
        catalog = json.loads(stdout.getvalue())
        self.assertEqual(sdk.ui_catalog(), catalog)
        self.assertEqual(set(catalog["events"]), sdk.UI_EVENTS)
        self.assertEqual(
            generator.generate(catalog),
            json.loads((ROOT / "schemas/ui-document-v1.schema.json").read_bytes()),
        )

    def test_rejects_missing_manifests_sdk_and_permissions(self):
        no_library = adjust(package("conquistas-avancadas"), "addon.json",
                            lambda item: item["permissions"].remove("library.read"))
        no_theme = adjust(package("tema-lavanda"), "addon.json",
                          lambda item: item["permissions"].remove("ui.theme"))
        no_extension = adjust(package(), "addon.json",
                              lambda item: (item.pop("extension"), item.update(permissions=[])))
        older_sdk = adjust(package(), "addon.json", lambda item: item.update(min_sdk_version="1.6.0"))
        for candidate, reason in ((no_library, "library.read"), (no_theme, "ui.theme"),
                                  (no_extension, "extension"), (older_sdk, "1.7.0")):
            with self.subTest(reason=reason), self.assertRaisesRegex(sdk.ValidationError, reason):
                sdk.validate(candidate)

    def test_rejects_bad_points_components_and_properties(self):
        for change, reason in (
            (lambda item: item["contributions"][0].update(point="app.privileged.internals"), "ponto de extensão"),
            (lambda item: item["contributions"][0]["components"][0].update(kind="html"), "componente desconhecido"),
            (lambda item: item["contributions"][0]["components"][0].update(kind="image"), "não é aceito"),
            (lambda item: item["contributions"][0]["components"][0]["props"].update(onclick="confirm(1)"), "onclick"),
            (lambda item: item["contributions"][1]["components"][0]["props"].update(
                text={"bind": "state.__proto__.value"}), "vínculo inválido"),
            (lambda item: item["contributions"][1]["components"][0]["props"].update(
                text={"bind": "state.ausente"}), "sem declaração"),
            (lambda item: item["contributions"][1]["components"][0]["props"].update(
                text={"bind": "item.nome"}), "repeat"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(sdk.ValidationError, reason):
                sdk.validate(view(package(), change))

    def test_rejects_bad_action_asset_state_and_target_references(self):
        def replace_props(item, **props):
            item["contributions"][0]["components"][0]["props"] = {"label": "Abrir", **props}

        for props, reason in (
            ({"action": "inexistente"}, "referência inexistente"),
            ({"target": "inexistente"}, "alvo não declarado"),
            ({"state": "nivel"}, "exige value"),
            ({"state": "inexistente", "value": True}, "referência inexistente"),
            ({"target": "painel", "state": "nivel"}, "exatamente um"),
        ):
            with self.subTest(props=props), self.assertRaisesRegex(sdk.ValidationError, reason):
                sdk.validate(view(package(), lambda item: replace_props(item, **props)))

    def test_rejects_modal_reference_cycle(self):
        def change(item):
            nodes = item["contributions"][-1]["components"]
            nodes[-1]["children"].append(
                {"id": "atalho-proprio", "kind": "button", "props": {"label": "Abrir", "target": "sobre"}}
            )
        with self.assertRaisesRegex(sdk.ValidationError, "circular"):
            sdk.validate(view(package(), change))

    def test_images_require_a_visual_resource_with_sha_and_bounded_dimensions(self):
        files = package("conquistas-avancadas")
        path = "payload/distintivo.png"
        with self.assertRaisesRegex(sdk.ValidationError, "SHA-256"):
            sdk.validate({**files, path: files[path] + b"x"})
        huge_png = bytearray(files[path])
        huge_png[16:20] = (65536).to_bytes(4, "big")
        digest = hashlib.sha256(huge_png).hexdigest()
        adjusted = view(files, lambda item: item["assets"][0].update(sha256=digest))
        with self.assertRaisesRegex(sdk.ValidationError, "512"):
            sdk.validate({**adjusted, path: bytes(huge_png)})

    def test_theme_has_no_freeform_css_or_light_backgrounds(self):
        for update, reason in (({"accent": "url(https://example.org)"}, "RRGGBB"),
                               ({"panel": "#FFFFFF"}, "escura"),
                               ({"radius": 99}, "6 e 24"), ({"position": "fixed"}, "position")):
            with self.subTest(reason=reason), self.assertRaisesRegex(sdk.ValidationError, reason):
                sdk.validate(view(package("tema-lavanda"), lambda item: item["theme"]["tokens"].update(update)))

    def test_respects_collection_and_point_limits(self):
        def many_items(item):
            item["collections"]["atividades"] = ["baixo"] * 129

        def many_headers(item):
            first = item["contributions"][0]
            for index in range(3):
                item["contributions"].append({**first, "id": f"extra-{index}", "components": [
                    {"id": f"botao-{index}", "kind": "button", "props": {"label": "Abrir", "target": "painel"}}
                ]})

        for change in (many_items, many_headers):
            with self.subTest(change=change), self.assertRaisesRegex(sdk.ValidationError, "limite"):
                sdk.validate(view(package(), change))


if __name__ == "__main__":
    unittest.main()
