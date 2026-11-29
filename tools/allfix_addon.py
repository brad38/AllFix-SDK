"""Validate, test and package All-Fix declarative addons with Python 3.11+."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import struct
import sys
import unicodedata
import uuid
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

MAX_FILES = 256
MAX_PACKAGE = 32 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
IDENTIFIER = re.compile(r"[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,7})(?:\.(?:0|[1-9][0-9]{0,7})){2}")
FILE_PART = re.compile(r"[a-zA-Z0-9_(][a-zA-Z0-9_.+() -]*(?<![ .])")
DEVICE = re.compile(r"^(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$|clock\$) *(?:\.|$)", re.I)
GITHUB_REPOSITORY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}")
GETALL_IDS = {"allfix.install.universal", "allfix.install.universal.preview"}
REF = re.compile(r"[A-Za-z0-9_.-]{1,100}")
EXTENSION_SDK = "1.6.0"
ADVANCED_UI_SDK = "1.7.0"
SERVICE_SDK = "1.8.0"
SERVICE_CATALOG = Path(__file__).resolve().parents[1] / "schemas" / "service-contract-v1.json"
MAX_RESOURCE = 1024 * 1024
GAME_TEXT_TYPES = {".txt", ".lang", ".lng", ".loc", ".po", ".csv"}
PERMISSIONS = {
    "ui.contribute", "library.read", "library.metadata.write", "events.subscribe",
    "storage.own", "addons.invoke", "network.download", "files.modify", "audio.play", "ui.theme",
}
STEP_GRANTS = {
    "notify": ("ui.contribute",), "modal": ("ui.contribute",),
    "setting.set": ("storage.own",), "metadata.set": ("storage.own", "library.read", "library.metadata.write"),
    "library.get": ("library.read",), "capability.invoke": ("addons.invoke",),
    "file.import": ("storage.own",), "file.download": ("network.download", "storage.own"),
    "file.extract": ("storage.own",), "file.apply": ("files.modify", "library.read", "storage.own"),
    "file.restore": ("files.modify", "library.read", "storage.own"), "audio.play": ("audio.play",),
}
STEPS = {
    "notify": {"text", "title"}, "modal": {"text", "title"},
    "setting.set": {"key", "value"}, "metadata.set": {"key", "value"},
    "library.get": set(), "capability.invoke": {"capability", "provider", "version"},
    "file.import": {"path"}, "file.restore": {"path"}, "file.download": {"path", "source", "sha256"},
    "file.extract": {"path", "source", "sha256"}, "file.apply": {"path", "source", "sha256"},
    "audio.play": {"source", "sha256"},
}
EVENTS = {
    "app.started", "app.stopping", "download.started", "download.completed",
    "installation.started", "installation.completed", "game.added", "game.removed", "game.started", "game.stopped",
    "settings.changed",
    "addon.enabled", "addon.disabled",
}
UI_EVENTS = {
    "ui.page.opened", "ui.page.closed", "ui.game.selected", "ui.project.selected",
    "ui.context.changed", "ui.action.completed", "ui.form.submitted", "ui.theme.changed",
}
EVENTS |= UI_EVENTS
INTERACTIVE_STEPS = {"file.import", "file.download", "file.apply", "file.restore"}


class ValidationError(ValueError):
    """The addon failed a documented validation rule."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


@lru_cache(maxsize=1)
def service_catalog() -> dict:
    return json.loads(SERVICE_CATALOG.read_bytes())


def identifier(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) <= 100
        and bool(IDENTIFIER.fullmatch(value)) and not DEVICE.match(value)
    )


def text(value: object, maximum: int) -> bool:
    return isinstance(value, str) and len(value.encode("utf-16-le")) // 2 <= maximum


def version(value: object, label: str) -> tuple[int, ...]:
    require(isinstance(value, str) and bool(VERSION.fullmatch(value)), f"{label}: esperado x.y.z")
    return tuple(map(int, value.split(".")))


def safe_path(value: str) -> None:
    require(
        0 < len(value) <= 240 and all(
            FILE_PART.fullmatch(part) and not DEVICE.match(part)
            for part in value.split("/")
        ),
        f"caminho inválido no pacote: {value!r}",
    )


def check_names(names: list[str]) -> None:
    require(0 < len(names) <= MAX_FILES, f"o pacote deve conter de 1 a {MAX_FILES} arquivos")
    unique = set()
    for name in names:
        safe_path(name)
        folded = name.casefold()
        require(folded not in unique, f"arquivo duplicado: {name}")
        unique.add(folded)
    for name in unique:
        parts = name.split("/")
        require(
            all("/".join(parts[:prefix]) not in unique for prefix in range(1, len(parts))),
            f"arquivo e diretório têm o mesmo caminho: {name}",
        )


def ordinary(info: os.stat_result) -> bool:
    return (
        not stat.S_ISLNK(info.st_mode)
        and not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    )


def source_files(folder: Path) -> dict[str, bytes]:
    absolute = folder.absolute()
    for ancestor in [absolute, *absolute.parents]:
        require(ordinary(ancestor.lstat()), f"pasta com link ou ponto de junção: {ancestor}")
    require(absolute.is_dir(), f"pasta de origem inexistente: {absolute}")
    paths = []
    expanded = 0

    def fail(error: OSError) -> None:
        raise error

    for directory, children, files in os.walk(absolute, followlinks=False, onerror=fail):
        parent = Path(directory)
        for child in children:
            path = parent / child
            safe_path(path.relative_to(absolute).as_posix())
            require(ordinary(path.lstat()), f"pasta do addon com link ou ponto de junção: {path}")
        for filename in files:
            path = parent / filename
            info = path.lstat()
            require(ordinary(info) and stat.S_ISREG(info.st_mode), f"arquivo irregular: {path}")
            expanded += info.st_size
            require(len(paths) < MAX_FILES and expanded <= MAX_PACKAGE, "pacote excede os limites de arquivos ou de tamanho")
            paths.append((path.relative_to(absolute).as_posix(), path, info.st_size))
    check_names([name for name, _, _ in paths])
    contents = {}
    for name, path, size in paths:
        with path.open("rb") as reader:
            data = reader.read(size + 1)
        require(len(data) == size, f"o tamanho mudou durante a leitura: {name}")
        contents[name] = data
    return contents


def read_zip(file: Path) -> dict[str, bytes]:
    info = file.lstat()
    require(ordinary(info) and stat.S_ISREG(info.st_mode), "o ZIP deve ser um arquivo normal")
    require(info.st_size <= MAX_PACKAGE, "o ZIP excede 32 MiB")
    with ZipFile(file) as archive:
        entries = archive.infolist()
        check_names([entry.orig_filename for entry in entries])
        require(sum(entry.file_size for entry in entries) <= MAX_PACKAGE, "o conteúdo expandido excede 32 MiB")
        files = {}
        for entry in entries:
            mode = (entry.external_attr >> 16) & 0o170000
            require(
                not entry.is_dir() and mode in (0, stat.S_IFREG) and not entry.external_attr & 0x400,
                f"entrada irregular: {entry.filename}",
            )
            require(
                not (entry.flag_bits & 1) and entry.compress_type in (ZIP_DEFLATED, ZIP_STORED),
                f"use Deflate ou Store e entradas sem senha: {entry.filename}",
            )
            with archive.open(entry) as reader:
                data = reader.read(entry.file_size + 1)
                require(
                    len(data) == entry.file_size,
                    f"o tamanho da entrada diverge do ZIP: {entry.filename}",
                )
                files[entry.filename] = data
        return files


def object_pairs(items: list[tuple[str, object]]) -> dict:
    value = {}
    for key, item in items:
        require(key not in value, f"chave JSON repetida: {key!r}")
        value[key] = item
    return value


def reject_constant(value: str) -> None:
    raise ValidationError(f"número JSON inválido: {value}")


def json_object(data: bytes, name: str) -> dict:
    require(0 < len(data) <= MAX_JSON, f"{name}: documento vazio ou acima de 2 MiB")
    try:
        parsed = json.loads(data.decode("utf-8"), object_pairs_hook=object_pairs, parse_constant=reject_constant)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as error:
        raise ValidationError(f"{name}: {error}") from error
    require(isinstance(parsed, dict), f"{name}: esperado um objeto JSON")
    pending = [(parsed, 1)]
    while pending:
        node, depth = pending.pop()
        if isinstance(node, dict):
            require(depth <= 24, f"{name}: profundidade JSON acima de 24")
            for key, child in node.items():
                key.encode("utf-8")
                pending.append((child, depth + 1))
        elif isinstance(node, list):
            require(depth <= 24, f"{name}: profundidade JSON acima de 24")
            pending.extend((child, depth + 1) for child in node)
        elif isinstance(node, str):
            node.encode("utf-8")
        elif isinstance(node, float):
            require(float("-inf") < node < float("inf"), f"{name}: número fora do intervalo")
    return parsed


def read_document(files: dict[str, bytes], name: str) -> dict:
    require(name in files, f"falta {name} na raiz do pacote")
    return json_object(files[name], name)


def update_source(source: object) -> None:
    if source is None:
        return
    require(isinstance(source, dict), "update deve ser um objeto")
    require(
        set(source) <= {"repository", "asset_name", "include_prereleases"},
        "update contém campos desconhecidos",
    )
    repository = source.get("repository")
    require(
        isinstance(repository, str) and bool(GITHUB_REPOSITORY.fullmatch(repository)),
        "update.repository deve usar o formato autor/projeto do GitHub",
    )
    asset = source.get("asset_name")
    require(
        isinstance(asset, str) and 0 < len(asset) <= 180
        and asset.endswith(".zip") and asset.count("{version}") <= 1,
        "update.asset_name deve identificar um ZIP e aceitar até um {version}",
    )
    expanded = asset.replace("{version}", "1.2.3")
    require("/" not in expanded, "update.asset_name deve conter apenas o nome do arquivo")
    safe_path(expanded)
    require(type(source.get("include_prereleases", False)) is bool, "include_prereleases deve ser booleano")


def remote_recipe(addon_id: str, matching: list[dict]) -> None:
    require(len(matching) == 1 and not matching[0]["match"],
            "installation.recipe.remote requer exatamente uma resposta com match vazio")
    result = matching[0]["result"]
    index = result.get("index_path")
    require(isinstance(index, str) and index.endswith(".json"), "index_path deve apontar para um documento JSON")
    safe_path(index)
    base = result.get("base_url")
    repository = result.get("repository")
    ref = result.get("ref")
    if base is None:
        require(isinstance(repository, str) and bool(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository))
                and len(repository) <= 200, "repositório GitHub inválido")
        require(isinstance(ref, str) and bool(REF.fullmatch(ref)) and ref not in {".", ".."}, "referência GitHub inválida")
        base = f"https://raw.githubusercontent.com/{repository}/{ref}/"
    else:
        require(isinstance(base, str) and len(base) <= 512 and repository is None and ref is None,
                "base_url requer uma origem HTTPS sem repository nem ref")
    uri = urlsplit(base)
    host = uri.hostname or ""
    require(
        uri.scheme == "https" and bool(re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", host))
        and not re.fullmatch(r"[0-9.]+", host) and not host.endswith(".localhost")
        and uri.port in (None, 443) and uri.username is None
        and not uri.query and not uri.fragment and uri.path.endswith("/"),
        "use uma pasta HTTPS com nome de host público e porta padrão",
    )
    if uri.path != "/":
        safe_path(uri.path.strip("/"))
    catalog_ref = result.get("catalog_ref")
    require(
        catalog_ref is None or addon_id == "allfix.install.universal.preview"
        and isinstance(catalog_ref, str) and bool(re.fullmatch(r"[0-9a-fA-F]{40}", catalog_ref)),
        "catalog_ref requer o ID de prévia do GetAll e um commit Git",
    )
    if addon_id in GETALL_IDS:
        prefix = "/brad38/GetAll-Addon/"
        reference = uri.path[len(prefix):].removesuffix("/")
        require(
            host == "raw.githubusercontent.com"
            and uri.path[:len(prefix)].lower() == prefix.lower() and index == "index.json"
            and (reference == "main" if addon_id == "allfix.install.universal"
                 else re.fullmatch(r"[0-9a-fA-F]{40}", reference)),
            "origem GetAll incompatível com o ID estável ou de prévia",
        )


def records(container: dict, field: str, maximum: int) -> list[dict]:
    value = container.get(field, [])
    require(isinstance(value, list) and len(value) <= maximum and all(isinstance(item, dict) for item in value),
            f"{field}: use até {maximum} objetos")
    return value


def label(value: object, maximum: int) -> bool:
    return text(value, maximum) and bool(value.strip()) and all(
        unicodedata.category(char) != "Cc" or char in "\r\n\t" for char in value
    )


def fields_only(record: dict, allowed: set[str]) -> None:
    unknown = sorted(set(record) - allowed)
    require(not unknown, f"propriedades não reconhecidas: {', '.join(unknown)}")


def named_records(items: list[dict], field: str) -> set[str]:
    ids = [item.get("id") for item in items]
    require(all(map(identifier, ids)) and len(set(ids)) == len(ids), f"{field}: identificadores inválidos ou duplicados")
    return set(ids)


def field_type(field: dict, *, setting: bool = False) -> None:
    fields_only(field, {"id", "label", "type", "choices", "default"} if setting else {"id", "label", "type", "choices"})
    kind = field.get("type") if setting else field.get("type", "text")
    require(kind in ("text", "toggle", "choice"), "type deve ser text, toggle ou choice")
    require(label(field.get("label"), 120), "label inválido")
    if kind == "choice":
        choices = field.get("choices")
        require(isinstance(choices, list) and 1 <= len(choices) <= 24
                and all(label(option, 120) for option in choices) and len(set(choices)) == len(choices),
                "choices deve conter opções de texto distintas")
    else:
        require(field.get("choices") is None, "choices exige o tipo choice")
    if setting:
        require(field_value(kind, field.get("choices"), field.get("default")), "default incompatível com o tipo da configuração")


def field_value(kind: str, choices: list[str] | None, value: object) -> bool:
    return (kind == "text" and text(value, 500) and all(unicodedata.category(char) != "Cc" for char in value)
            or kind == "toggle" and type(value) is bool or kind == "choice" and value in choices)


def scalar(value: object) -> bool:
    return type(value) is bool or type(value) in (int, float) and -sys.float_info.max <= value <= sys.float_info.max or field_value("text", None, value)


def validate_audio(data: bytes) -> None:
    require(
        45 <= len(data) <= MAX_RESOURCE and data[:4] == b"RIFF"
        and data[8:16] == b"WAVEfmt " and data[36:40] == b"data",
        "use WAV PCM de até cinco segundos",
    )
    riff_size, = struct.unpack_from("<I", data, 4)
    fmt_size, codec, channels, rate, byte_rate, block, bits = struct.unpack_from("<IHHIIHH", data, 16)
    data_size, = struct.unpack_from("<I", data, 40)
    require(
        riff_size == len(data) - 8 and fmt_size == 16 and codec == 1
        and channels in (1, 2) and 8000 <= rate <= 48000 and bits in (8, 16)
        and block == channels * (bits // 8) and byte_rate == rate * block
        and data_size == len(data) - 44 and data_size % block == 0 and data_size <= byte_rate * 5,
        "use WAV PCM de até cinco segundos",
    )


def step_shape(step: dict, permissions: list[str], settings: dict[str, dict],
               dependencies: list[dict], inputs: dict[str, dict], files: dict[str, bytes]) -> None:
    kind = step.get("kind")
    require(isinstance(kind, str) and kind in STEP_GRANTS, f"operação desconhecida: {kind!r}")
    for permission in STEP_GRANTS[kind]:
        require(permission in permissions, f"{kind} requer {permission}")
    fields_only(step, STEPS[kind] | {"kind"})
    if kind in ("notify", "modal"):
        require(label(step.get("text"), 2000), f"{kind} exige text")
        if "title" in step:
            require(label(step["title"], 120), f"{kind}: title inválido")
    elif kind in ("setting.set", "metadata.set"):
        key = step.get("key")
        value = step.get("value")
        require(identifier(key), f"{kind} exige key")
        if kind == "setting.set":
            require(key in settings, "setting.set exige uma configuração declarada")
        if isinstance(value, dict):
            field = value.get("field")
            require(set(value) == {"field"} and isinstance(field, str) and field in inputs, "referência a campo inválida")
            if kind == "setting.set":
                definition = inputs[field]
                setting = settings[key]
                require(definition.get("type", "text") == setting["type"]
                        and set(definition.get("choices") or []) <= set(setting.get("choices") or []),
                        "campo e configuração têm tipos incompatíveis")
        elif kind == "setting.set":
            setting = settings[key]
            require(field_value(setting["type"], setting.get("choices"), value), "valor de configuração inválido")
        else:
            require(scalar(value), "metadata.set exige valor escalar")
    elif kind == "capability.invoke":
        target = (step.get("capability"), step.get("version"), step.get("provider"))
        require(any(target == (item["capability"], item["version"], item.get("provider"))
                    for item in dependencies), "capability.invoke precisa de uma dependência declarada")
    elif kind != "library.get":
        if kind != "audio.play":
            require(isinstance(step.get("path"), str), f"{kind} exige path")
            safe_path(step["path"])
            if kind in {"file.apply", "file.restore"}:
                require(Path(step["path"]).suffix.lower() in GAME_TEXT_TYPES,
                        f"{kind} exige um caminho de recurso de texto")
        if kind in ("file.download", "file.extract", "file.apply", "audio.play"):
            source = step.get("source")
            digest = step.get("sha256")
            require(isinstance(source, str) and isinstance(digest, str) and bool(re.fullmatch(r"[0-9a-fA-F]{64}", digest)),
                    f"{kind} exige source e SHA-256")
            if kind == "file.download":
                uri = urlsplit(source)
                host = uri.hostname or ""
                require(
                    len(source) <= 2048 and uri.scheme == "https" and uri.username is None
                    and bool(re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host, re.IGNORECASE))
                    and not re.fullmatch(r"[0-9.]+", host) and not host.endswith(".localhost")
                    and not uri.query and not uri.fragment and uri.port in (None, 443),
                    "file.download exige HTTPS público sem credenciais, consulta ou fragmento",
                )
            else:
                relative = source.removeprefix("package:") if kind == "file.apply" else source
                safe_path(relative)
                if kind == "audio.play" or source.startswith("package:"):
                    require(relative in files, f"recurso ausente: {relative}")
                    require(hashlib.sha256(files[relative]).hexdigest() == digest.lower(), f"SHA-256 não confere: {relative}")
                if kind == "audio.play":
                    require(relative.lower().endswith(".wav"), "audio.play exige um arquivo WAV")
                    validate_audio(files[relative])
                if kind == "file.apply" and source.startswith("package:"):
                    data = files[relative]
                    require(len(data) <= MAX_RESOURCE and b"\0" not in data, "recurso de texto empacotado inválido")
                    data.decode("utf-8")


SERVICE_DATA_KEY = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}")
SERVICE_HOST = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+")
PROGRAM_OPERANDS = {
    "push": "value", "input": "path", "get": "key", "load": "key", "store": "key",
    "emit": "key", "jump": "target", "jump_if": "target",
}
PROGRAM_NO_OPERANDS = frozenset(
    "at length dup pop add sub mul div mod eq ne lt lte gt gte and or not concat halt".split()
)


def service_key(value: object) -> bool:
    return (isinstance(value, str) and bool(SERVICE_DATA_KEY.fullmatch(value))
            and value not in ("constructor", "prototype", "__proto__"))


def service_binding(value: object) -> str | None:
    if isinstance(value, dict) and set(value) == {"bind"} and isinstance(value["bind"], str):
        return value["bind"]
    return None


def check_binding(binding: str, fields: set[str]) -> bool:
    parts = binding.split(".")
    return (len(binding) <= 240 and len(parts) <= 5 and all(map(service_key, parts[1:]))
            and (parts[0] in {"result", "event"}
                 or parts[0] == "fields" and len(parts) == 2 and parts[1] in fields))


def service_data(value: object, *, fields: set[str] | None = None, depth: int = 0) -> bool:
    if depth > 8:
        return False
    binding = service_binding(value) if fields is not None else None
    if binding is not None:
        return check_binding(binding, fields)
    if isinstance(value, dict):
        return len(value) <= 32 and all(
            service_key(key) and service_data(item, fields=fields, depth=depth + 1)
            for key, item in value.items())
    if isinstance(value, list):
        return len(value) <= 128 and all(service_data(item, fields=fields, depth=depth + 1) for item in value)
    if isinstance(value, str):
        return text(value, 16384)
    if type(value) in {int, float}:
        try:
            return math.isfinite(value)
        except OverflowError:
            return False
    return value is None or type(value) is bool


def topic(value: object) -> bool:
    return identifier(value) and value.startswith("custom.")


def service_endpoint(value: object, websocket: bool, permissions: list[str]) -> str:
    require(isinstance(value, str) and 0 < len(value) <= 2048 and value == value.strip()
            and not any(char in value for char in "?#\\\r\n\t"), "endereço de rede inválido")
    url = urlsplit(value)
    scheme = "wss" if websocket else "https"
    local = "ws" if websocket else "http"
    host = url.hostname or ""
    require(url.username is None and url.password is None, "credenciais na URL não são aceitas")
    if host == "127.0.0.1":
        require(url.scheme == local and url.port not in (None, 0, 80) and "network.loopback" in permissions,
                "a conexão local exige network.loopback e porta explícita")
        return f"{local}://{host}:{url.port}"
    require(url.scheme == scheme and url.port in (None, 443)
            and bool(SERVICE_HOST.fullmatch(host)) and not re.fullmatch(r"[0-9.]+", host)
            and not host.endswith(".localhost"), "use um domínio público HTTPS ou WSS")
    return f"{scheme}://{host}"


def runtime_program(files: dict[str, bytes]) -> None:
    require("program.json" in files and 0 < len(files["program.json"]) <= 65536,
            "program.json ausente ou acima de 64 KiB")
    program = read_document(files, "program.json")
    require(set(program) == {"schema_version", "instructions"}
            and type(program["schema_version"]) is int and program["schema_version"] == 1,
            "program.json: contrato de programa inválido")
    instructions = records(program, "instructions", 512)
    require(instructions and any(item.get("op") == "halt" for item in instructions),
            "o programa precisa de instruções e de halt")
    for instruction in instructions:
        op = instruction.get("op")
        require(isinstance(op, str) and (op in PROGRAM_OPERANDS or op in PROGRAM_NO_OPERANDS),
                f"instrução de programa indisponível: {op!r}")
        operand = PROGRAM_OPERANDS.get(op)
        if operand is None:
            require(set(instruction) == {"op"}, f"{op}: instrução sem operandos")
            continue
        require(set(instruction) == {"op", operand}, f"{op}: esperado {operand}")
        value = instruction[operand]
        valid = {
            "value": value is None or type(value) is bool
            or type(value) is int and -(2 ** 63) <= value < 2 ** 63 or text(value, 512),
            "path": isinstance(value, list) and len(value) <= 8 and all(map(service_key, value)),
            "key": service_key(value),
            "target": type(value) is int and 0 <= value < len(instructions),
        }
        require(valid[operand], f"{op}: operando fora dos limites do programa")


def service_manifest(files: dict[str, bytes], manifest: dict) -> None:
    permissions = manifest["permissions"]
    if not (set(permissions).intersection(service_catalog()["revocable_permissions"])
            or "service_origins" in manifest or "program" in manifest):
        return
    require(manifest["extension"] == "extension.json"
            and version(manifest.get("min_sdk_version"), "min_sdk_version") >= (1, 8, 0),
            f"os serviços exigem SDK {SERVICE_SDK} e uma extensão declarada")
    if "runtime.program" in permissions or "program" in manifest:
        require(manifest.get("program") == "program.json" and "runtime.program" in permissions,
                "program.json e runtime.program devem ser declarados juntos")
        runtime_program(files)
    if "service_origins" in manifest:
        origins = manifest["service_origins"]
        require("network.request" in permissions and isinstance(origins, list) and 0 < len(origins) <= 8
                and all(isinstance(item, str) for item in origins) and len(set(origins)) == len(origins),
                "declare até oito origens de rede únicas e a permissão network.request")
        for origin in origins:
            canonical = service_endpoint(origin, origin.startswith(("ws://", "wss://")), permissions)
            require(origin == canonical, "declare somente a origem normalizada, sem caminho")


def service_shape(step: dict, manifest: dict, topics: list[str], fields: set[str]) -> dict:
    require(version(manifest.get("min_sdk_version"), "min_sdk_version") >= (1, 8, 0),
            f"os serviços exigem SDK {SERVICE_SDK}")
    fields_only(step, {"kind", "service", "operation", "version", "arguments"})
    name = step.get("service")
    operation = step.get("operation")
    contract = service_catalog()["services"].get(name) if isinstance(name, str) else None
    require(contract is not None and isinstance(operation, str) and operation in contract["operations"]
            and step.get("version") == contract["version"], "serviço, operação ou versão desconhecida")
    specification = contract["operations"][operation]
    permissions = manifest["permissions"]
    for permission in specification["permissions"]:
        require(permission in permissions, f"{name}/{operation} exige {permission}")
    arguments = step.get("arguments", {})
    require(isinstance(arguments, dict) and len(json.dumps(arguments, ensure_ascii=False).encode("utf-8")) <= 32768
            and set(specification["required"]) <= set(arguments) <= set(specification["arguments"]),
            "os argumentos não correspondem ao contrato do serviço ou excedem 32 KiB")
    for key, value in arguments.items():
        kind = specification["arguments"][key]
        binding = service_binding(value) if kind in {"payload", "object", "session"} else None
        if binding is not None:
            require(check_binding(binding, fields), f"{key}: origem de dados vinculada inválida")
        elif kind == "path":
            require(isinstance(value, str), f"{key}: caminho relativo obrigatório")
            safe_path(value)
        elif kind in {"https", "websocket"}:
            origin = service_endpoint(value, kind == "websocket", permissions)
            require(origin in manifest.get("service_origins", []), "origem não autorizada no manifesto")
        elif kind == "session":
            require(isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", value)
                    and uuid.UUID(value).int != 0, "identificador de sessão inválido")
        else:
            predicates = {
                "id": lambda: identifier(value),
                "topic": lambda: value in topics,
                "sha256": lambda: isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value),
                "scope": lambda: value == "addon" or value == "game" and "library.read" in permissions,
                "method": lambda: value in ("GET", "POST", "PUT", "PATCH", "DELETE"),
                "seconds": lambda: type(value) is int and 1 <= value <= 20,
                "object": lambda: isinstance(value, dict) and service_data(value, fields=fields),
                "payload": lambda: service_data(value, fields=fields),
            }
            require(kind in predicates and predicates[kind](), f"{key}: valor incompatível com o serviço")
    require(arguments.get("method") != "GET" or "body" not in arguments, "GET não aceita corpo")
    return specification


def extension_files(files: dict[str, bytes], manifest: dict, responses: list[dict]) -> None:
    require(manifest["manifest_version"] == 1, "versão do manifesto não suportada")
    permissions = manifest["permissions"]
    if manifest.get("extension") is None:
        require(permissions == [], "permissions exige uma extensão declarada")
        require("ui" not in manifest, "ui exige extension.json")
        require("program" not in manifest and "service_origins" not in manifest,
                "program e service_origins exigem extension.json")
        return
    require(manifest["extension"] == "extension.json", "extension deve apontar para extension.json")
    require(version(manifest.get("min_sdk_version"), "min_sdk_version") >= (1, 6, 0),
            f"extension exige SDK {EXTENSION_SDK} ou mais recente")
    known_permissions = PERMISSIONS.union(service_catalog()["revocable_permissions"])
    require(len(permissions) <= 20 and all(isinstance(value, str) and value in known_permissions for value in permissions)
            and len(set(permissions)) == len(permissions), "permissão desconhecida ou duplicada")
    service_manifest(files, manifest)
    extension = read_document(files, "extension.json")
    fields_only(extension, {"schema_version", "pages", "actions", "settings", "subscriptions", "dependencies", "provides", "event_topics"})
    require(type(extension.get("schema_version")) is int and extension["schema_version"] == 1,
            "schema_version de extension.json deve ser 1")
    require("pages" in extension and "actions" in extension, "extension.json exige pages e actions")
    pages = records(extension, "pages", 12)
    actions = records(extension, "actions", 32)
    settings = records(extension, "settings", 24)
    subscriptions = records(extension, "subscriptions", 24)
    dependencies = records(extension, "dependencies", 24)
    provided = records(extension, "provides", 24)
    topics = extension.get("event_topics", [])
    needs_service_sdk = version(manifest["min_sdk_version"], "min_sdk_version") >= (1, 8, 0)
    if "event_topics" in extension:
        prefix = f"custom.{manifest['id']}."
        require(needs_service_sdk and "events.publish" in permissions and isinstance(topics, list)
                and 0 < len(topics) <= 12 and all(topic(item) and item.startswith(prefix) for item in topics)
                and len(set(topics)) == len(topics), "declare tópicos próprios com SDK 1.8.0 e events.publish")
    named_records(pages, "pages")
    action_ids = named_records(actions, "actions")
    named_records(settings, "settings")
    named_records(provided, "provides")
    for collection, permission in ((pages or settings, "ui.contribute"), (settings, "storage.own"),
                                   (subscriptions, "events.subscribe")):
        require(not collection or permission in permissions, f"contribuição requer {permission}")

    declared = set()
    for item in dependencies:
        fields_only(item, {"capability", "provider", "version", "optional"})
        capability = item.get("capability")
        provider = item.get("provider")
        revision = item.get("version")
        require(identifier(capability) and (provider is None or identifier(provider)), "dependência com identificador inválido")
        version(revision, "versão de dependência")
        require(type(item.get("optional", False)) is bool, "optional deve ser booleano")
        require(provider != manifest["id"] and not capability.startswith(manifest["id"] + "."), "dependência circular direta")
        require(capability not in declared, "dependência duplicada")
        declared.add(capability)
    defined = {rule["capability"] for rule in responses}
    for item in provided:
        fields_only(item, {"id", "version"})
        prefix = manifest["id"] + "."
        require(item["id"].startswith(prefix) and "." not in item["id"][len(prefix):] and item["id"] in defined,
                "capacidade fornecida precisa de um nome único no namespace do addon e de uma resposta")
        version(item.get("version"), "versão da capacidade")
    for setting in settings:
        field_type(setting, setting=True)
    requires_interaction = set()
    for action in actions:
        fields_only(action, {"id", "title", "fields", "steps"})
        require(label(action.get("title"), 120), "ação exige title")
        fields = records(action, "fields", 12)
        named_records(fields, "fields")
        for field in fields:
            field_type(field)
        steps = records(action, "steps", 16)
        require(bool(steps), "ação exige ao menos uma operação")
        for step in steps:
            if step.get("kind") == "service.invoke":
                contract = service_shape(step, manifest, topics, {field["id"] for field in fields})
                if contract["interactive"]:
                    requires_interaction.add(action["id"])
                continue
            if isinstance(step.get("kind"), str) and step["kind"] in INTERACTIVE_STEPS:
                requires_interaction.add(action["id"])
            step_shape(step, permissions, {setting["id"]: setting for setting in settings}, dependencies,
                       {field["id"]: field for field in fields}, files)
    for page in pages:
        fields_only(page, {"id", "title", "placement", "cards"})
        require(label(page.get("title"), 120) and page.get("placement", "sidebar") in ("sidebar", "game", "library"),
                "página com título ou placement inválido")
        if page.get("placement") in ("game", "library"):
            require("library.read" in permissions, "páginas de jogo ou biblioteca exigem library.read")
        require("cards" in page, "página exige cards")
        cards = records(page, "cards", 16)
        named_records(cards, "cards")
        for card in cards:
            fields_only(card, {"id", "title", "text", "actions"})
            require(label(card.get("title"), 120) and (card.get("text") is None or label(card["text"], 2000)), "card com title ou text inválido")
            links = card.get("actions")
            require(isinstance(links, list) and len(links) <= 12
                    and all(isinstance(item, str) and item in action_ids for item in links)
                    and len(set(links)) == len(links), "card com ações ausentes ou duplicadas")
    events = set()
    service_events = service_catalog()["events"]
    for subscription in subscriptions:
        fields_only(subscription, {"event", "action", "enabled_setting", "filter"})
        event = subscription.get("event")
        action = subscription.get("action")
        require(isinstance(event, str) and (event in EVENTS or event in service_events
                or topic(event) and needs_service_sdk and "addons.invoke" in permissions)
                and isinstance(action, str) and action in action_ids,
                "inscrição em evento com nome ou ação inválida")
        require(event not in UI_EVENTS or version(manifest["min_sdk_version"], "min_sdk_version") >= (1, 7, 0),
                f"eventos de interface exigem SDK {ADVANCED_UI_SDK} ou mais recente")
        require(event not in service_events or needs_service_sdk and service_events[event] in permissions,
                "eventos de serviços exigem SDK 1.8.0 e permissão para o serviço")
        require((event, action) not in events, "inscrição em evento duplicada")
        events.add((event, action))
        enabled_setting = subscription.get("enabled_setting")
        require(enabled_setting is None or any(item["id"] == enabled_setting and item["type"] == "toggle" for item in settings),
                "enabled_setting exige o ID de uma configuração do tipo toggle")
        target = next(item for item in actions if item["id"] == action)
        require(not target.get("fields") and action not in requires_interaction,
                "evento exige ação sem campos nem operações interativas")
        if "filter" in subscription:
            filters = subscription["filter"]
            require(needs_service_sdk and isinstance(filters, dict) and service_data(filters),
                    "filter exige um objeto JSON e SDK 1.8.0")


UI_CATALOG = Path(__file__).resolve().parents[1] / "schemas" / "ui-contract-v1.json"
UI_PATH_SEGMENT = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}")
UI_HASH = re.compile(r"[0-9a-fA-F]{64}")
UI_FORBIDDEN = {"__proto__", "constructor", "prototype"}
UI_FORMATS = {"text", "number", "percent", "count", "date"}
UI_OPERATORS = {"eq", "ne", "gt", "gte", "lt", "lte", "truthy", "falsy"}
UI_SCOPES = {"settings", "state", "collections", "context", "metadata", "result", "progress", "event", "item"}


def ui_catalog() -> dict:
    return json.loads(UI_CATALOG.read_bytes())


def ui_path(value: object) -> bool:
    parts = value.split(".") if isinstance(value, str) else []
    return 2 <= len(parts) <= 4 and len(value) <= 240 and parts[0] in UI_SCOPES and all(
        UI_PATH_SEGMENT.fullmatch(part) and part not in UI_FORBIDDEN for part in parts[1:]
    )


def ui_scalar(value: object) -> bool:
    return value is None or type(value) is bool or text(value, 500) or ui_number(value)


def ui_data(value: object, name: str) -> None:
    if isinstance(value, dict):
        require(len(value) <= 16, f"{name}: registro excede os limites")
        for key, child in value.items():
            require(UI_PATH_SEGMENT.fullmatch(key) and key not in UI_FORBIDDEN, f"{name}: chave inválida {key!r}")
            require(ui_scalar(child), f"{name}: o registro aceita valores escalares")
    else:
        require(ui_scalar(value), f"{name}: use valores escalares ou registros")


def ui_asset(asset: dict, files: dict[str, bytes]) -> None:
    fields_only(asset, {"id", "path", "sha256"})
    path, digest = asset.get("path"), asset.get("sha256")
    require(isinstance(path, str) and path.lower().endswith(".png") and isinstance(digest, str) and UI_HASH.fullmatch(digest),
            "recurso visual exige um PNG empacotado com SHA-256")
    safe_path(path)
    data = files.get(path, b"")
    require(33 <= len(data) <= 256 * 1024 and data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR",
            f"imagem PNG ausente, inválida ou acima de 256 KiB: {path}")
    width, height = struct.unpack_from(">II", data, 16)
    require(0 < width <= 512 and 0 < height <= 512, f"imagem excede 512 × 512: {path}")
    require(hashlib.sha256(data).hexdigest() == digest.lower(), f"SHA-256 não confere: {path}")
    offset, has_data = 33, False
    while offset <= len(data) - 12:
        size, chunk = struct.unpack_from(">I4s", data, offset)
        end = offset + size + 12
        require(end <= len(data), f"PNG truncado: {path}")
        if chunk == b"IEND":
            require(size == 0 and end == len(data) and has_data, f"PNG não tem imagem completa: {path}")
            return
        require(chunk in {b"IDAT", b"PLTE", b"tRNS", b"sRGB", b"gAMA", b"pHYs"},
                f"Tipo de bloco PNG indisponível: {path}")
        has_data |= chunk == b"IDAT"
        offset = end
    raise ValidationError(f"PNG sem fim de imagem: {path}")


def ui_number(value: object) -> bool:
    return type(value) in (int, float) and -1_000_000_000 <= value <= 1_000_000_000


def ui_theme(theme: object, catalog: dict) -> None:
    require(isinstance(theme, dict), "theme deve ser um objeto")
    fields_only(theme, {"order", "tokens"})
    ui_order(theme)
    tokens = theme.get("tokens")
    require(isinstance(tokens, dict) and bool(tokens), "theme exige tokens")
    fields_only(tokens, set(catalog["theme"]))
    for token, value in tokens.items():
        kind = catalog["theme"][token]
        if kind in {"color", "dark_color"}:
            require(isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value), f"{token} exige #RRGGBB")
            if kind == "dark_color":
                rgb = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
                rgb = [part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in rgb]
                require(sum(part * factor for part, factor in zip(rgb, (0.2126, 0.7152, 0.0722))) <= 0.18,
                        f"{token} exige uma cor de fundo escura")
        elif kind == "radius":
            require(type(value) is int and 6 <= value <= 24, "radius exige inteiro entre 6 e 24")
        elif kind == "density":
            require(value in ("compact", "comfortable"), "density inválida")


def ui_order(record: dict) -> None:
    order = record.get("order", 0)
    require(type(order) is int and -100 <= order <= 100, "order deve ser inteiro entre -100 e 100")


def ui_property(value: object, kind: str, catalog: dict, check_path) -> bool:
    dynamic = kind in {"text", "number", "boolean", "scalar", "collection"}
    if dynamic and isinstance(value, dict):
        fields_only(value, {"bind", "format", "fallback"})
        path = value.get("bind")
        check_path(path)
        require("format" not in value or kind != "collection" and isinstance(value["format"], str) and value["format"] in UI_FORMATS,
                "formatação de vínculo inválida")
        require("fallback" not in value or not isinstance(value["fallback"], dict) and
                ui_property(value["fallback"], kind, catalog, check_path), "fallback tem tipo incompatível")
        require(kind != "collection" or path.split(".")[0] in {"collections", "result"},
                "vínculo de coleção deve apontar para collections ou result")
        return True
    if kind == "text":
        return text(value, 2000)
    if kind == "number":
        return ui_number(value)
    if kind == "boolean":
        return type(value) is bool
    if kind == "scalar":
        return ui_scalar(value)
    if kind == "key":
        return identifier(value) and value not in UI_FORBIDDEN
    if kind == "collection":
        if not isinstance(value, list) or len(value) > catalog["limits"]["items"]:
            return False
        for item in value:
            ui_data(item, "coleção")
        return True
    if kind == "choices":
        return isinstance(value, list) and 0 < len(value) <= 24 and all(
            label(choice, 120) for choice in value
        ) and len(set(value)) == len(value)
    if kind == "columns":
        return isinstance(value, list) and 0 < len(value) <= 8 and all(
            isinstance(column, dict) and set(column) == {"key", "label"}
            and isinstance(column["key"], str) and UI_PATH_SEGMENT.fullmatch(column["key"])
            and column["key"] not in UI_FORBIDDEN and label(column["label"], 100)
            for column in value
        ) and len({column["key"] for column in value}) == len(value)
    return kind in catalog["choices"] and value in catalog["choices"][kind]


def ui_controls(kind: str, props: dict, state: dict, settings: dict) -> None:
    if kind == "button":
        require(sum(key in props for key in ("action", "target", "state")) == 1,
                "button exige exatamente um action, target ou state")
        require(("state" in props) == ("value" in props), "button com state exige value")
    if kind not in {"checkbox", "switch", "textbox", "select", "slider"}:
        return
    require(("state" in props) != ("setting" in props), f"{kind} exige exatamente um state ou setting")
    state_name, setting_name = props.get("state"), props.get("setting")
    if setting_name is not None:
        setting = settings[setting_name]
        setting_type = {"checkbox": "toggle", "switch": "toggle", "textbox": "text", "select": "choice"}[kind]
        require(setting["type"] == setting_type, f"{kind}: tipo de configuração incompatível")
        if kind == "select" and "choices" in props:
            require(set(props["choices"]) == set(setting["choices"]), "select deve usar as opções da configuração")
        return
    initial = state[state_name]
    if kind in {"checkbox", "switch"}:
        require(type(initial) is bool, f"{kind}: state deve começar como booleano")
    elif kind == "textbox":
        require(isinstance(initial, str), "textbox: state deve começar como texto")
    elif kind == "select":
        require(initial in props.get("choices", ()), "select: choices deve incluir o valor inicial de state")
    elif kind == "slider":
        minimum, maximum, step = (props.get(key, default) for key, default in (("min", 0), ("max", 100), ("step", 1)))
        require(all(map(ui_number, (minimum, maximum, step, initial)))
                and -100000 <= minimum < maximum <= 100000 and minimum <= initial <= maximum and 0 < step <= maximum - minimum,
                "slider exige state numérico, limites constantes e step positivo")


def ui_document(files: dict[str, bytes], manifest: dict, extension: dict) -> None:
    catalog = ui_catalog()
    limits, points, kinds = (catalog[key] for key in ("limits", "points", "components"))
    require("ui.json" in files and 0 < len(files["ui.json"]) <= limits["document_bytes"],
            "ui.json ausente ou acima do limite")
    document = read_document(files, "ui.json")
    fields_only(document, {"schema_version", "contributions", "state", "collections", "assets", "theme"})
    require(type(document.get("schema_version")) is int and document["schema_version"] == catalog["schema_version"],
            "schema_version de ui.json incompatível")
    require("contributions" in document, "ui.json exige contributions")
    contributions = records(document, "contributions", limits["contributions"])
    named_records(contributions, "contributions")
    state, collections = document.get("state", {}), document.get("collections", {})
    for keyset, name in ((state, "state"), (collections, "collections")):
        require(isinstance(keyset, dict) and len(keyset) <= limits[name], f"{name}: limite excedido")
        require(all(UI_PATH_SEGMENT.fullmatch(key) and key not in UI_FORBIDDEN for key in keyset), f"{name}: chave inválida")
    require(all(map(ui_scalar, state.values())), "state aceita apenas valores escalares")
    for key, items in collections.items():
        require(isinstance(items, list) and len(items) <= limits["items"], f"collections.{key}: limite de itens excedido")
        for item in items:
            ui_data(item, f"collections.{key}")
    assets = records(document, "assets", limits["assets"])
    asset_ids = named_records(assets, "assets")
    for asset in assets:
        ui_asset(asset, files)
    permissions = manifest["permissions"]
    if "theme" in document:
        require("ui.theme" in permissions, "theme exige ui.theme")
        ui_theme(document["theme"], catalog)

    action_ids = {item["id"] for item in extension["actions"]}
    settings = {item["id"]: item for item in extension.get("settings", [])}
    contribution_ids = {item["id"] for item in contributions}
    node_ids = set()
    page_ids = {item["id"] for item in contributions if item.get("point") == "app.navigation.items"}
    targets = set(page_ids)
    links = []
    totals = {}

    def nodes(items: list[dict], point: dict, depth: int, in_repeat: bool = False,
              parent_kind: str | None = None, modal: str | None = None) -> None:
        require(depth <= limits["depth"], "árvore de componentes excede a profundidade")
        for node in items:
            fields_only(node, {"id", "kind", "props", "children", "when"})
            node_id, kind = node.get("id"), node.get("kind")
            require(identifier(node_id) and node_id not in node_ids and node_id not in contribution_ids,
                    "ID de componente duplicado ou inválido")
            node_ids.add(node_id)
            require(len(node_ids) <= limits["components"], "limite total de componentes excedido")
            require(isinstance(kind, str) and kind in kinds, f"componente desconhecido: {kind!r}")
            require(depth > 1 or kind in point["kinds"], f"{kind} não é aceito neste ponto de extensão")
            require(kind != "tab" or parent_kind == "tabs", "tab exige um pai tabs")
            component = kinds[kind]

            def check_path(value: object) -> None:
                require(ui_path(value), f"caminho de vínculo inválido: {value!r}")
                scope, key, *_ = value.split(".")
                require(scope != "item" or in_repeat, "item só pode ser usado dentro de repeat")
                if scope == "context":
                    require(len(value.split(".")) == 2 and key in {"gameId", "projectId", "title", "version", "page"},
                            f"campo de context indisponível: {key}")
                    if key != "page":
                        require("library.read" in permissions, "context exige library.read")
                if scope == "metadata":
                    require("library.read" in permissions, f"{scope} exige library.read")
                    require("library.metadata.write" in permissions, "metadata exige library.metadata.write")
                if scope == "event":
                    require("events.subscribe" in permissions, "event exige events.subscribe")
                declarations = {"settings": settings, "state": state, "collections": collections}
                if scope in declarations:
                    require(key in declarations[scope], f"vínculo sem declaração: {value}")

            props = node.get("props", {})
            require(isinstance(props, dict), "props deve ser um objeto")
            fields_only(props, set(component["properties"]))
            require(set(component["required"]) <= set(props), f"{kind}: faltam propriedades obrigatórias")
            for key, value in props.items():
                require(ui_property(value, component["properties"][key], catalog, check_path),
                        f"{kind}.{key}: propriedade incompatível")
            for prop, known in (("asset", asset_ids), ("action", action_ids), ("state", state), ("setting", settings)):
                require(prop not in props or props[prop] in known, f"{kind}.{prop}: referência inexistente")
            ui_controls(kind, props, state, settings)
            if kind == "button" and "state" in props and not isinstance(props["value"], dict):
                current, update = state[props["state"]], props["value"]
                require(type(current) is type(update) or ui_number(current) and ui_number(update),
                        "button: value incompatível com state")
            require(kind != "repeat" or not in_repeat, "repetições aninhadas não são permitidas")
            if kind in {"modal", "notification"}:
                require(node_id not in targets and not in_repeat, "alvo de modal ou notificação duplicado ou dentro de repeat")
                targets.add(node_id)
                modal = node_id
            if "target" in props:
                links.append((modal, props["target"]))

            if "when" in node:
                condition = node["when"]
                require(isinstance(condition, dict), "when deve ser um objeto")
                fields_only(condition, {"path", "op", "value"})
                check_path(condition.get("path"))
                op = condition.get("op")
                require(isinstance(op, str) and op in UI_OPERATORS and ("value" not in condition if op in ("truthy", "falsy")
                                               else "value" in condition and ui_scalar(condition["value"])),
                        "condição inválida")
            children = records(node, "children", limits["children"])
            group = component["children"]
            require(group != "none" or "children" not in node, f"{kind} não pode conter filhos")
            require(group != "tabs" or children and all(item.get("kind") == "tab" for item in children),
                    "tabs precisa conter componentes tab")
            require(group != "menu" or all(item.get("kind") in ("button", "submenu", "divider", "text", "status") for item in children),
                    "menu aceita button, submenu, divider, text e status")
            require(kind != "repeat" or children, "repeat exige ao menos um componente filho")
            if children:
                nodes(children, point, depth + 1, in_repeat or kind == "repeat", kind, modal)

    def page_buttons(components: list[dict]):
        for component in components:
            kind = component["kind"]
            if kind == "button":
                yield component["id"]
            if kind not in {"repeat", "modal", "notification"}:
                yield from page_buttons(component.get("children", []))

    for contribution in contributions:
        fields_only(contribution, {"id", "point", "order", "title", "components", "navigation"})
        point_name = contribution.get("point")
        require(isinstance(point_name, str) and point_name in points, f"ponto de extensão desconhecido: {point_name!r}")
        point = points[point_name]
        ui_order(contribution)
        require("title" not in contribution or label(contribution["title"], 100), "title inválido")
        require(point_name not in {"app.navigation.items", "store.game.details.tabs", "library.game.contextmenu"}
                or "title" in contribution, "páginas e abas exigem title")
        if point["scope"] in {"game", "project"}:
            require("library.read" in permissions, f"{point_name} exige library.read")
        count = totals.get(point_name, 0) + 1
        require(count <= point["limit"], f"{point_name}: excede o limite de contribuições")
        totals[point_name] = count
        components = records(contribution, "components", limits["children"])
        require(bool(components), "contribuição exige componentes")
        nodes(components, point, 1, modal=contribution["id"])
        if "navigation" in contribution:
            navigation = contribution["navigation"]
            profile = catalog["page_navigation"]
            minimum = profile["min_sdk_version"]
            require(point_name == profile["point"] and version(manifest["min_sdk_version"], "min_sdk_version")
                    >= version(minimum, "SDK"), f"navigation exige {profile['point']} e SDK {minimum}")
            require(isinstance(navigation, dict), "navigation precisa ser objeto")
            fields_only(navigation, {"presentation", "directional", "shortcuts"})
            require("presentation" not in navigation or navigation["presentation"] in profile["presentations"],
                    "Apresentação de página inválida")
            require("directional" not in navigation or type(navigation["directional"]) is bool,
                    "directional precisa ser booleano")
            shortcuts = navigation.get("shortcuts", {})
            require(isinstance(shortcuts, dict) and len(shortcuts) <= profile["max_shortcuts"],
                    "shortcuts inválido ou acima do limite")
            buttons = set(page_buttons(components))
            require(all((key in profile["shortcut_keys"] or re.fullmatch(profile["shortcut_character_pattern"], key))
                        and isinstance(target, str) and target in buttons for key, target in shortcuts.items()),
                    "Cada atalho exige uma tecla permitida e um botão da própria página")
    graph = {}
    for source, target in links:
        require(target in targets, f"alvo não declarado: {target}")
        if source is not None:
            graph.setdefault(source, []).append(target)
    walked, active = set(), set()

    def walk(target: str) -> None:
        require(target not in active, f"referência circular entre modais: {target}")
        if target not in walked:
            active.add(target)
            for item in graph.get(target, ()):
                walk(item)
            active.remove(target)
            walked.add(target)

    for target in graph:
        walk(target)


def validate(files: dict[str, bytes], sdk: str | None = None) -> tuple[dict, list[dict]]:
    manifest = read_document(files, "addon.json")
    require(
        type(manifest.get("manifest_version")) is int and manifest.get("api_version") == "1.0"
        and manifest.get("entrypoint") == "responses.json",
        "addon.json: manifesto, API ou ponto de entrada incompatível",
    )
    require(identifier(manifest.get("id")), "id inválido")
    require(text(manifest.get("name"), 100) and bool(manifest["name"].strip()), "name precisa conter de 1 a 100 caracteres")
    version(manifest.get("version"), "version")
    for field, limit in (("author", 160), ("description", 2000)):
        require(manifest.get(field) is None or text(manifest[field], limit), f"{field} excede o limite de {limit}")
    priority = manifest.get("priority", 0)
    require(type(priority) is int and -100 <= priority <= 100, "priority fora do intervalo -100 a 100")
    capabilities = manifest.get("capabilities")
    require(
        isinstance(capabilities, list) and 0 < len(capabilities) <= 32
        and all(map(identifier, capabilities)) and len(set(capabilities)) == len(capabilities),
        "capabilities deve conter de 1 a 32 identificadores únicos",
    )
    require(isinstance(manifest.get("permissions"), list), "permissions deve ser uma lista")
    minimum = version(manifest["min_sdk_version"], "min_sdk_version") if manifest.get("min_sdk_version") is not None else None
    maximum = version(manifest["max_sdk_version"], "max_sdk_version") if manifest.get("max_sdk_version") is not None else None
    require(minimum is None or maximum is None or minimum <= maximum, "os limites de versão do SDK estão invertidos")
    if sdk is not None:
        target = version(sdk, "SDK alvo")
        require(
            (minimum is None or minimum <= target) and (maximum is None or target <= maximum),
            f"o complemento é incompatível com o SDK {sdk}",
        )
    update_source(manifest.get("update"))
    responses = read_document(files, "responses.json").get("responses")
    require(isinstance(responses, list) and len(responses) <= 256, "responses deve conter até 256 regras")
    for rule in responses:
        require(
            isinstance(rule, dict) and rule.get("capability") in capabilities
            and isinstance(rule.get("match"), dict) and isinstance(rule.get("result"), dict),
            "regra com capacidade não declarada ou match/result inválido",
        )
    if "installation.recipe.remote" in capabilities:
        remote_recipe(manifest["id"], [rule for rule in responses if rule["capability"] == "installation.recipe.remote"])
    extension_files(files, manifest, responses)
    if "ui" in manifest:
        require(manifest["ui"] == "ui.json", "ui deve apontar para ui.json")
        require(minimum is not None and minimum >= (1, 7, 0),
                f"ui.json exige min_sdk_version {ADVANCED_UI_SDK} ou mais recente")
        require("ui.contribute" in manifest["permissions"], "ui.json exige ui.contribute")
        ui_document(files, manifest, read_document(files, "extension.json"))
    else:
        require("ui.theme" not in manifest["permissions"], "ui.theme exige ui.json")
    return manifest, responses


def read_package(path: Path) -> dict[str, bytes]:
    return source_files(path) if path.is_dir() else read_zip(path)


def write_package(path: Path, output: Path, sdk: str | None) -> str:
    require(path.is_dir(), "build e pack exigem uma pasta de origem")
    destination = output.resolve()
    require(not destination.is_relative_to(path.resolve()), "escolha um arquivo de saída fora da pasta de origem")
    require(destination.suffix.lower() == ".zip", "o arquivo de saída deve ter extensão .zip")
    files = source_files(path)
    validate(files, sdk)
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name)
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    if output.stat().st_size > MAX_PACKAGE:
        output.unlink()
        raise ValidationError("o ZIP excede 32 MiB depois de compactado")
    return hashlib.sha256(output.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")


def initialize(folder: Path, addon_id: str, name: str, advanced: bool = False, theme: bool = False,
               program: bool = False) -> None:
    advanced = advanced or program
    require(identifier(addon_id) and not addon_id.startswith("allfix."), "use um ID exclusivo fora do namespace allfix.*")
    require(text(name, 100) and bool(name.strip()), "informe um nome entre 1 e 100 caracteres")
    capability = f"{addon_id}.info"
    require(identifier(capability), "o ID com o sufixo .info excede o limite")
    require(advanced or not theme, "--theme exige --advanced")
    folder.mkdir()
    manifest = {
        "manifest_version": 1,
        "id": addon_id,
        "name": name,
        "version": "1.0.0",
        "api_version": "1.0",
        "entrypoint": "responses.json",
        "capabilities": [capability],
        "permissions": ["ui.contribute"],
        "min_sdk_version": EXTENSION_SDK,
        "extension": "extension.json",
    }
    if advanced:
        manifest.update(ui="ui.json", min_sdk_version=ADVANCED_UI_SDK)
    if theme:
        manifest["permissions"].append("ui.theme")
    if program:
        manifest.update(program="program.json", min_sdk_version=SERVICE_SDK)
        manifest["permissions"].extend(("runtime.program", "addon.data.read", "addon.data.write"))
        write_json(folder / "program.json", {
            "schema_version": 1,
            "instructions": [
                {"op": "push", "value": 6},
                {"op": "push", "value": 7},
                {"op": "mul"},
                {"op": "emit", "key": "score"},
                {"op": "halt"},
            ],
        })
    write_json(folder / "addon.json", manifest)
    write_json(folder / "responses.json", {
        "responses": [{"capability": capability, "match": {}, "result": {"label": name}}],
    })
    actions = [{"id": "hello", "title": "Saudar", "steps": [
        {"kind": "notify", "text": "Olá! Seu complemento foi carregado."},
    ]}]
    if program:
        actions = [
            {"id": "hello", "title": "Calcular e salvar", "steps": [
                {"kind": "service.invoke", "service": "runtime.program", "version": "1.0.0", "operation": "evaluate"},
                {"kind": "service.invoke", "service": "addon.data", "version": "1.0.0", "operation": "set",
                 "arguments": {"key": "calculo", "value": {"bind": "result"}}},
            ]},
            {"id": "load", "title": "Ler o cálculo salvo", "steps": [
                {"kind": "service.invoke", "service": "addon.data", "version": "1.0.0", "operation": "get",
                 "arguments": {"key": "calculo"}},
            ]},
        ]
    write_json(folder / "extension.json", {
        "schema_version": 1,
        "pages": [] if advanced else [{"id": "intro", "title": name, "cards": [
            {"id": "welcome", "title": "Bem-vindo", "text": "Primeira contribuição do seu addon.", "actions": ["hello"]},
        ]}],
        "actions": actions,
    })
    if advanced:
        document = {
            "schema_version": 1,
            "state": {"mostrar": False},
            "contributions": [
                {"id": "painel", "point": "app.navigation.items", "title": name, "components": [
                    {"id": "boas-vindas", "kind": "heading", "props": {"text": name}},
                    {"id": "detalhes", "kind": "switch",
                     "props": {"label": "Mostrar detalhes", "state": "mostrar"}},
                    {"id": "dica", "kind": "text", "props": {"text": "Esta região reage ao controle acima."},
                     "when": {"path": "state.mostrar", "op": "truthy"}},
                    {"id": "saudar", "kind": "button", "props": {"label": "Saudar", "action": "hello"}},
                ]},
                {"id": "atalho", "point": "app.header.actions", "components": [
                    {"id": "abrir", "kind": "button", "props": {"label": "Abrir painel", "target": "painel"}},
                ]},
                {"id": "situacao", "point": "app.footer.status", "components": [
                    {"id": "pronto", "kind": "status", "props": {"text": "Painel ativo", "tone": "accent"}},
                ]},
            ],
        }
        if theme:
            document["theme"] = {"tokens": {"accent": "#8B67D6", "panel": "#282036", "radius": 14}}
        if program:
            document["contributions"][0]["components"] = [
                {"id": "boas-vindas", "kind": "heading", "props": {"text": name}},
                {"id": "calcular", "kind": "button", "props": {"label": "Calcular e salvar", "action": "hello"}},
                {"id": "ler", "kind": "button", "props": {"label": "Ler cálculo salvo", "action": "load"}},
                {"id": "resultado", "kind": "counter",
                 "props": {"value": {"bind": "result.value.score", "fallback": 0}, "label": "Resultado"}},
            ]
            del document["state"]
        write_json(folder / "ui.json", document)


def equal_json(left: object, right: object) -> bool:
    # The host compares structured JSON, so booleans must stay distinct from numbers.
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(equal_json(value, right[key]) for key, value in left.items())
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(equal_json(a, b) for a, b in zip(left, right))
    return left == right


def check_cases(rules: list[dict], cases_path: Path) -> int:
    with cases_path.open("rb") as source:
        cases = json_object(source.read(MAX_JSON + 1), str(cases_path)).get("cases")
    require(isinstance(cases, list) and 0 < len(cases) <= 256, "informe de 1 a 256 casos de teste")
    for index, case in enumerate(cases, start=1):
        require(
            isinstance(case, dict) and identifier(case.get("capability")) and isinstance(case.get("payload"), dict)
            and isinstance(case.get("expected"), list),
            f"caso {index}: esperado capability, payload e expected",
        )
        payload = case["payload"]
        matches = [
            rule["result"] for rule in rules if rule["capability"] == case["capability"]
            and all(key in payload and equal_json(value, payload[key]) for key, value in rule["match"].items())
        ]
        require(equal_json(matches[:1], case["expected"]), f"caso {index}: resultados diferentes de expected")
    return len(cases)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(prog="allfix-addon")
    commands = cli.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="cria um projeto declarativo")
    init.add_argument("path", type=Path)
    init.add_argument("--id", required=True)
    init.add_argument("--name", required=True)
    init.add_argument("--advanced", action="store_true", help="cria ui.json e declara SDK 1.7.0")
    init.add_argument("--theme", action="store_true", help="inclui uma paleta de exemplo no projeto avançado")
    init.add_argument("--program", action="store_true", help="cria um programa isolado com interface SDK 1.8.0")
    commands.add_parser("points", help="mostra o catálogo de interface em JSON")
    commands.add_parser("services", help="mostra o catálogo de operações e permissões em JSON")
    for operation in ("validate", "build", "pack", "inspect", "test"):
        parser = commands.add_parser(operation)
        parser.add_argument("path", type=Path)
        parser.add_argument("--sdk", metavar="X.Y.Z", help="verifica compatibilidade com este SDK")
        if operation in {"build", "pack"}:
            parser.add_argument("--out", type=Path, required=True)
        if operation == "test":
            parser.add_argument("--cases", type=Path, required=True)
    arguments = cli.parse_args(argv)
    try:
        if arguments.command == "init":
            initialize(arguments.path, arguments.id, arguments.name, arguments.advanced, arguments.theme, arguments.program)
            print(f"Criado {arguments.path}")
        elif arguments.command == "points":
            print(json.dumps(ui_catalog(), ensure_ascii=False, indent=2))
        elif arguments.command == "services":
            print(json.dumps(service_catalog(), ensure_ascii=False, indent=2))
        elif arguments.command in {"build", "pack"}:
            digest = write_package(arguments.path, arguments.out, arguments.sdk)
            print(f"{digest}  {arguments.out}")
        else:
            files = read_package(arguments.path)
            manifest, responses = validate(files, arguments.sdk)
            if arguments.command == "inspect":
                data = {
                    "manifest": manifest,
                    "responses": len(responses),
                    "files": [{"path": path, "size": len(content)} for path, content in sorted(files.items())],
                }
                if arguments.path.is_file():
                    data["sha256"] = hashlib.sha256(arguments.path.read_bytes()).hexdigest()
                print(json.dumps(data, ensure_ascii=False, indent=2))
            elif arguments.command == "test":
                count = check_cases(responses, arguments.cases)
                print(f"{count} casos de resposta aprovados")
            else:
                print(f"Válido: {manifest['id']} {manifest['version']}")
    except (ValidationError, ValueError, OSError, RuntimeError, BadZipFile) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
