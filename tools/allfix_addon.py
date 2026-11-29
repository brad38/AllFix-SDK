"""Validate, test and package All-Fix declarative addons with Python 3.11+."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import struct
import sys
import unicodedata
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
MAX_RESOURCE = 1024 * 1024
GAME_TEXT_TYPES = {".txt", ".lang", ".lng", ".loc", ".po", ".csv"}
PERMISSIONS = {
    "ui.contribute", "library.read", "library.metadata.write", "events.subscribe",
    "storage.own", "addons.invoke", "network.download", "files.modify", "audio.play",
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
INTERACTIVE_STEPS = {"file.import", "file.download", "file.apply", "file.restore"}


class ValidationError(ValueError):
    """The addon failed a documented validation rule."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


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


def extension_files(files: dict[str, bytes], manifest: dict, responses: list[dict]) -> None:
    require(manifest["manifest_version"] == 1, "versão do manifesto não suportada")
    permissions = manifest["permissions"]
    if manifest.get("extension") is None:
        require(permissions == [], "permissions exige uma extensão declarada")
        return
    require(manifest["extension"] == "extension.json", "extension deve apontar para extension.json")
    require(version(manifest.get("min_sdk_version"), "min_sdk_version") >= (1, 6, 0),
            f"extension exige SDK {EXTENSION_SDK} ou mais recente")
    require(all(isinstance(value, str) and value in PERMISSIONS for value in permissions)
            and len(set(permissions)) == len(permissions), "permissão desconhecida ou duplicada")
    extension = read_document(files, "extension.json")
    fields_only(extension, {"schema_version", "pages", "actions", "settings", "subscriptions", "dependencies", "provides"})
    require(type(extension.get("schema_version")) is int and extension["schema_version"] == 1,
            "schema_version de extension.json deve ser 1")
    require("pages" in extension and "actions" in extension, "extension.json exige pages e actions")
    pages = records(extension, "pages", 12)
    actions = records(extension, "actions", 32)
    settings = records(extension, "settings", 24)
    subscriptions = records(extension, "subscriptions", 24)
    dependencies = records(extension, "dependencies", 24)
    provided = records(extension, "provides", 24)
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
    for subscription in subscriptions:
        fields_only(subscription, {"event", "action", "enabled_setting"})
        event = subscription.get("event")
        action = subscription.get("action")
        require(isinstance(event, str) and event in EVENTS and isinstance(action, str) and action in action_ids,
                "inscrição em evento com nome ou ação inválida")
        require((event, action) not in events, "inscrição em evento duplicada")
        events.add((event, action))
        enabled_setting = subscription.get("enabled_setting")
        require(enabled_setting is None or any(item["id"] == enabled_setting and item["type"] == "toggle" for item in settings),
                "enabled_setting exige o ID de uma configuração do tipo toggle")
        target = next(item for item in actions if item["id"] == action)
        require(not target.get("fields") and not any(step["kind"] in INTERACTIVE_STEPS for step in target["steps"]),
                "evento exige ação sem campos nem operações interativas")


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


def initialize(folder: Path, addon_id: str, name: str) -> None:
    require(identifier(addon_id) and not addon_id.startswith("allfix."), "use um ID exclusivo fora do namespace allfix.*")
    require(text(name, 100) and bool(name.strip()), "informe um nome entre 1 e 100 caracteres")
    capability = f"{addon_id}.info"
    require(identifier(capability), "o ID com o sufixo .info excede o limite")
    folder.mkdir()
    write_json(folder / "addon.json", {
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
    })
    write_json(folder / "responses.json", {
        "responses": [{"capability": capability, "match": {}, "result": {"label": name}}],
    })
    write_json(folder / "extension.json", {
        "schema_version": 1,
        "pages": [{"id": "intro", "title": name, "cards": [
            {"id": "welcome", "title": "Bem-vindo", "text": "Primeira contribuição do seu addon.", "actions": ["hello"]},
        ]}],
        "actions": [{"id": "hello", "title": "Saudar", "steps": [
            {"kind": "notify", "text": "Olá! Seu complemento foi carregado."},
        ]}],
    })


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
            initialize(arguments.path, arguments.id, arguments.name)
            print(f"Criado {arguments.path}")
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
