"""Compatibility and rejection tests for the service and program contracts."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import allfix_addon as sdk


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def change(files, name, edit):
    value = json.loads(files[name])
    edit(value)
    return {**files, name: json.dumps(value).encode()}


class ServiceTests(unittest.TestCase):
    def test_discover_services_and_initialize_program(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            project = Path(folder) / "example"
            self.assertEqual(sdk.main(["init", str(project), "--id", "dev.test", "--name", "Teste", "--program"]), 0)
            sdk.validate(sdk.source_files(project), "1.8.0")
            with self.assertRaises(sdk.ValidationError):
                sdk.validate(sdk.source_files(project), "1.7.0")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(sdk.main(["services"]), 0)
            catalog = json.loads(output.getvalue())
            self.assertEqual(catalog["min_sdk_version"], "1.8.0")
            self.assertTrue(catalog["services"]["network.session"]["operations"]["open"]["interactive"])

    def test_rejects_unknown_instructions_unbounded_jumps_and_large_programs(self):
        files = sdk.source_files(EXAMPLES / "calculo-programavel")
        for instruction in (
            {"op": "system.exec"},
            {"op": "jump", "target": 5},
            {"op": "push", "value": 2 ** 63},
            {"op": "input", "path": ["constructor"]},
        ):
            with self.subTest(instruction=instruction), self.assertRaises(sdk.ValidationError):
                sdk.validate(change(files, "program.json", lambda value: value["instructions"].__setitem__(0, instruction)))
        with self.assertRaisesRegex(sdk.ValidationError, "64 KiB"):
            sdk.validate({**files, "program.json": files["program.json"] + b" " * 65536})
        with self.assertRaisesRegex(sdk.ValidationError, "program.json"):
            sdk.validate(change(files, "addon.json", lambda value: value.pop("program")))

    def test_service_permission_and_contract_required(self):
        files = sdk.source_files(EXAMPLES / "calculo-programavel")
        with self.assertRaisesRegex(sdk.ValidationError, "addon.data.write"):
            sdk.validate(change(files, "addon.json", lambda value: value["permissions"].remove("addon.data.write")))
        with self.assertRaisesRegex(sdk.ValidationError, "versão desconhecida"):
            sdk.validate(change(files, "extension.json", lambda value: value["actions"][0]["steps"][0].update(version="2.0.0")))
        with self.assertRaisesRegex(sdk.ValidationError, "valor incompatível"):
            sdk.validate(change(files, "extension.json", lambda value: value["actions"][0]["steps"][1]["arguments"].update(
                value={"score": {"bind": "fields.desconhecido"}}
            )))

    def test_rejects_dynamic_paths_and_network_targets(self):
        files = sdk.source_files(EXAMPLES / "recurso-em-fluxo")
        with self.assertRaisesRegex(sdk.ValidationError, "caminho relativo"):
            sdk.validate(change(files, "extension.json", lambda value: value["actions"][0]["steps"][0]["arguments"].update(
                path={"bind": "result.path"}
            )))
        with self.assertRaisesRegex(sdk.ValidationError, "caminho inválido"):
            sdk.validate(change(files, "extension.json", lambda value: value["actions"][0]["steps"][0]["arguments"].update(
                path="../outro/recurso.txt"
            )))
        room = sdk.source_files(EXAMPLES / "sala-local")
        for url in ("ws://127.0.0.1:8766/sala", "wss://intranet.example.org", "ws://127.0.0.1:8765/sala?value=1"):
            with self.subTest(url=url), self.assertRaises(sdk.ValidationError):
                sdk.validate(change(room, "extension.json", lambda value: value["actions"][0]["steps"][0]["arguments"].update(url=url)))
        with self.assertRaisesRegex(sdk.ValidationError, "network.loopback"):
            sdk.validate(change(room, "addon.json", lambda value: value["permissions"].remove("network.loopback")))

    def test_custom_events_require_same_namespace_and_noninteractive_subscriber(self):
        producer = sdk.source_files(EXAMPLES / "fonte-eventos")
        with self.assertRaisesRegex(sdk.ValidationError, "tópicos próprios"):
            sdk.validate(change(producer, "extension.json", lambda value: value.update(event_topics=["custom.outro.placar"])))
        consumer = sdk.source_files(EXAMPLES / "conquistas-programaveis")
        with self.assertRaisesRegex(sdk.ValidationError, "inscrição em evento"):
            sdk.validate(change(consumer, "addon.json", lambda value: value["permissions"].remove("addons.invoke")))
        with self.assertRaisesRegex(sdk.ValidationError, "operações interativas"):
            sdk.validate(change(consumer, "extension.json", lambda value: value["subscriptions"][0].update(action="api")))
        with self.assertRaisesRegex(sdk.ValidationError, "filter exige"):
            sdk.validate(change(consumer, "extension.json", lambda value: value["subscriptions"][0].update(filter=["treino"])))

    def test_service_event_requires_consent_and_noninteractive_action(self):
        consumer = sdk.source_files(EXAMPLES / "conquistas-programaveis")
        receiving = change(consumer, "extension.json", lambda value: value.update(
            subscriptions=[{"event": "network.message", "action": "ler", "filter": {"state": "open"}}]
        ))
        sdk.validate(receiving, "1.8.0")
        missing = change(receiving, "extension.json", lambda value: value.update(
            actions=[item for item in value["actions"] if item["id"] != "api"]))
        missing = change(missing, "addon.json", lambda value: (
            value.pop("service_origins"), value["permissions"].remove("network.request")))
        with self.assertRaisesRegex(sdk.ValidationError, "eventos de serviços"):
            sdk.validate(missing, "1.8.0")

    def test_schemas_match_canonical_services_and_runtime_opcodes(self):
        root = EXAMPLES.parent / "schemas"
        program = json.loads((root / "program-v1.schema.json").read_bytes())
        instructions = program["properties"]["instructions"]["items"]["oneOf"]
        opcodes = {op for instruction in instructions for op in instruction["properties"]["op"]["enum"]}
        self.assertEqual(opcodes, sdk.PROGRAM_OPERANDS.keys() | sdk.PROGRAM_NO_OPERANDS)
        addon = json.loads((root / "addon-manifest-v1.schema.json").read_bytes())
        self.assertEqual(set(addon["properties"]["permissions"]["items"]["enum"]),
                         sdk.PERMISSIONS | set(sdk.service_catalog()["revocable_permissions"]))


if __name__ == "__main__":
    unittest.main()
