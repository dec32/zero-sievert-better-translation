"""Localize Workshop page text through the game's Steamworks flat API."""
import ctypes as ct
from datetime import datetime, timezone
import difflib
import json
import os
from pathlib import Path
import tempfile
import time

APP_ID = 1782120
LANGUAGES = ("english", "schinese", "tchinese", "japanese", "koreana")
INVALID_HANDLE = 2 ** 64 - 1


class QueryResult(ct.Structure):
    _pack_ = 8
    _fields_ = [("handle", ct.c_uint64), ("result", ct.c_int),
                ("returned", ct.c_uint32), ("total", ct.c_uint32),
                ("cached", ct.c_bool), ("cursor", ct.c_char * 256)]


class UpdateResult(ct.Structure):
    _pack_ = 8
    _fields_ = [("result", ct.c_int), ("needs_agreement", ct.c_bool),
                ("item_id", ct.c_uint64)]


class StringArray(ct.Structure):
    _pack_ = 8
    _fields_ = [("strings", ct.POINTER(ct.c_char_p)), ("count", ct.c_int32)]


class DetailsPrefix(ct.Structure):
    # Stable prefix of SteamUGCDetails_t. A larger receive buffer accommodates
    # SDK-version-specific fields after the prefix without assuming their layout.
    _pack_ = 8
    _fields_ = [("item_id", ct.c_uint64), ("result", ct.c_int),
                ("file_type", ct.c_int), ("creator_app", ct.c_uint32),
                ("consumer_app", ct.c_uint32), ("title", ct.c_char * 129),
                ("description", ct.c_char * 8000), ("owner", ct.c_uint64)]


def validate_text(data, label):
    if not isinstance(data, dict) or set(data) != {"title", "description"}:
        raise ValueError(f"{label}: expected exactly title and description")
    for field, limit in (("title", 128), ("description", 7999)):
        text = data[field]
        if not isinstance(text, str) or not text.strip() or "\0" in text:
            raise ValueError(f"{label}: {field} must be nonempty text without NUL characters")
        if len(text.encode("utf-8")) > limit:
            raise ValueError(f"{label}: {field} exceeds {limit} UTF-8 bytes")
    if "\n" in data["title"] or "\r" in data["title"]:
        raise ValueError(f"{label}: title must be a single line")
    return {key: value.replace("\r\n", "\n") for key, value in data.items()}


def yaml_module():
    try:
        import yaml
    except ImportError as error:
        raise ValueError("Install the Steam metadata dependency: python -m pip install -r requirements.txt") from error
    return yaml


def validate_tags(tags):
    if not isinstance(tags, list):
        raise ValueError("tags must be a list of strings; use [] to remove all tags")
    seen = set()
    for tag in tags:
        if (not isinstance(tag, str) or not tag or tag != tag.strip()
                or not tag.isprintable() or "," in tag or len(tag.encode("utf-8")) > 255):
            raise ValueError("Each tag must be printable, nonempty, at most 255 UTF-8 bytes, and contain no commas or surrounding spaces")
        if tag.casefold() in seen:
            raise ValueError(f"Duplicate tag: {tag}")
        seen.add(tag.casefold())
    return tags


def load_config(root):
    yaml = yaml_module()
    path = root / "metadata/steam.yaml"

    class Loader(yaml.SafeLoader):
        pass

    def mapping(loader, node):
        data = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=True)
            if not isinstance(key, str) or key in data:
                raise ValueError(f"{path}: mapping keys must be unique strings: {key!r}")
            data[key] = loader.construct_object(value_node, deep=True)
        return data

    Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    try:
        data = yaml.load(path.read_text(encoding="utf-8-sig"), Loader=Loader)
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: invalid YAML: {error}") from error
    if not isinstance(data, dict) or set(data) != {"app_id", "workshop_id", "tags", "languages"}:
        raise ValueError(f"{path}: expected app_id, workshop_id, tags, and languages")
    if type(data["app_id"]) is not int or data["app_id"] != APP_ID:
        raise ValueError(f"{path}: app_id must be {APP_ID}")
    item = str(data["workshop_id"])
    if not item.isascii() or not item.isdecimal() or not 0 < int(item) < INVALID_HANDLE:
        raise ValueError(f"{path}: workshop_id must identify an existing item")
    data["workshop_id"] = item
    data["tags"] = validate_tags(data["tags"])
    if not isinstance(data["languages"], dict) or set(data["languages"]) - set(LANGUAGES):
        raise ValueError(f"{path}: languages must use supported Steam API language codes")
    data["languages"] = {key: validate_text(value, key) for key, value in data["languages"].items()}
    return data


def write_config(root, config):
    yaml = yaml_module()

    class Dumper(yaml.SafeDumper):
        def increase_indent(self, flow=False, indentless=False):
            return super().increase_indent(flow, False)

        def choose_scalar_style(self):
            # Literal blocks preserve trailing spaces in text pulled from Steam.
            if self.event.style == "|":
                return "|"
            return super().choose_scalar_style()

    def string(dumper, value):
        return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|" if "\n" in value else None)

    class Description(str):
        pass

    Dumper.add_representer(str, string)
    Dumper.add_representer(Description, lambda dumper, value: dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|"))
    serialized = {**config, "languages": {key: {**value, "description": Description(value["description"])}
                                          for key, value in config["languages"].items()}}
    text = yaml.dump(serialized, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000)
    atomic_write(root / "metadata/steam.yaml", text)


class SteamClient:
    """Use the installed game's SDK; no downloaded SDK binaries or stored secrets."""

    def __init__(self, project):
        if os.name != "nt" or ct.sizeof(ct.c_void_p) != 8:
            raise ValueError("Steam publishing currently requires 64-bit Python on Windows")
        if project.game is None:
            raise ValueError("Set GAME_DIR to locate the game's steam_api64.dll")
        self.path = project.game / "steam_api64.dll"
        self.dll = ct.CDLL(str(self.path.resolve()))
        self.environment = {}
        self.active = False

    def bind(self, name, result, *args):
        try:
            function = getattr(self.dll, name)
        except AttributeError as error:
            raise ValueError(f"{self.path}: required SDK export is unavailable: {name}") from error
        function.restype, function.argtypes = result, list(args)
        return function

    def interface(self, name, versions):
        for version in versions:
            symbol = f"SteamAPI_{name}_v{version:03d}"
            if hasattr(self.dll, symbol):
                pointer = self.bind(symbol, ct.c_void_p)()
                if pointer:
                    return pointer
        raise ValueError(f"{self.path}: no supported {name} interface")

    def __enter__(self):
        self.environment = {key: os.environ.get(key) for key in ("SteamAppId", "SteamGameId")}
        for key in self.environment:
            os.environ[key] = str(APP_ID)
        try:
            error = ct.create_string_buffer(1024)
            code = self.bind("SteamAPI_InitFlat", ct.c_int, ct.c_void_p)(error)
            if code:
                raise ValueError(f"Steam initialization failed ({code}): {error.value.decode('utf-8', errors='replace')}; start and sign in to the Steam desktop client")
            self.active = True
            self.ugc = self.interface("SteamUGC", (20, 19, 18, 17))
            self.utils = self.interface("SteamUtils", (10,))
            self.user = self.interface("SteamUser", (23, 22, 21))
            if not self.bind("SteamAPI_ISteamUser_BLoggedOn", ct.c_bool, ct.c_void_p)(self.user):
                raise ValueError("Sign in to the Steam desktop client before publishing")
            actual_app = self.bind("SteamAPI_ISteamUtils_GetAppID", ct.c_uint32, ct.c_void_p)(self.utils)
            if actual_app != APP_ID:
                raise ValueError(f"Steam initialized for unexpected App ID {actual_app}")
            self.owner = self.bind("SteamAPI_ISteamUser_GetSteamID", ct.c_uint64, ct.c_void_p)(self.user)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *args):
        if self.active:
            self.bind("SteamAPI_Shutdown", None)()
            self.active = False
        for key, value in self.environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def call(self, call, structure, callback, timeout=60):
        if not call:
            raise ValueError("Steam rejected the asynchronous request")
        complete = self.bind("SteamAPI_ISteamUtils_IsAPICallCompleted", ct.c_bool,
                             ct.c_void_p, ct.c_uint64, ct.POINTER(ct.c_bool))
        result = self.bind("SteamAPI_ISteamUtils_GetAPICallResult", ct.c_bool,
                           ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_int,
                           ct.c_int, ct.POINTER(ct.c_bool))
        pump = self.bind("SteamAPI_RunCallbacks", None)
        failed = ct.c_bool()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            pump()
            if complete(self.utils, call, ct.byref(failed)):
                value = structure()
                if failed.value or not result(self.utils, call, ct.byref(value), ct.sizeof(value), callback, ct.byref(failed)) or failed.value:
                    raise ValueError("Steam request failed; no successful result was received")
                if value.result != 1:
                    raise ValueError(f"Steam request returned EResult {value.result}")
                return value
            time.sleep(0.1)
        raise TimeoutError("Timed out waiting for Steam; the request may still complete, so check remote state before retrying")

    def query(self, item, language):
        ids = (ct.c_uint64 * 1)(item)
        handle = self.bind("SteamAPI_ISteamUGC_CreateQueryUGCDetailsRequest", ct.c_uint64,
                           ct.c_void_p, ct.POINTER(ct.c_uint64), ct.c_uint32)(self.ugc, ids, 1)
        if handle == INVALID_HANDLE:
            raise ValueError("Steam rejected the Workshop query")
        try:
            for symbol, kind, value in (("SetLanguage", ct.c_char_p, language.encode()),
                                        ("SetReturnLongDescription", ct.c_bool, True),
                                        ("SetAllowCachedResponse", ct.c_uint32, 0)):
                if not self.bind("SteamAPI_ISteamUGC_" + symbol, ct.c_bool,
                                 ct.c_void_p, ct.c_uint64, kind)(self.ugc, handle, value):
                    raise ValueError(f"Steam rejected {symbol}")
            call = self.bind("SteamAPI_ISteamUGC_SendQueryUGCRequest", ct.c_uint64,
                             ct.c_void_p, ct.c_uint64)(self.ugc, handle)
            result = self.call(call, QueryResult, 3401)
            if result.handle != handle or result.returned != 1:
                raise ValueError(f"Steam did not return Workshop item {item}")
            buffer = ct.create_string_buffer(16384)
            if not self.bind("SteamAPI_ISteamUGC_GetQueryUGCResult", ct.c_bool,
                             ct.c_void_p, ct.c_uint64, ct.c_uint32, ct.c_void_p)(self.ugc, handle, 0, buffer):
                raise ValueError("Cannot read Workshop query result")
            details = DetailsPrefix.from_buffer(buffer)
            if details.item_id != item or details.consumer_app != APP_ID or details.result != 1:
                raise ValueError("Workshop result does not match the expected item and game")
            text = {"title": details.title.decode("utf-8"),
                    "description": details.description.decode("utf-8")}
            count = self.bind("SteamAPI_ISteamUGC_GetQueryUGCNumTags", ct.c_uint32,
                              ct.c_void_p, ct.c_uint64, ct.c_uint32)(self.ugc, handle, 0)
            tags = []
            for index in range(count):
                tag = ct.create_string_buffer(256)
                if not self.bind("SteamAPI_ISteamUGC_GetQueryUGCTag", ct.c_bool,
                                 ct.c_void_p, ct.c_uint64, ct.c_uint32, ct.c_uint32,
                                 ct.c_void_p, ct.c_uint32)(self.ugc, handle, 0, index, tag, len(tag)):
                    raise ValueError("Cannot read a Workshop tag")
                tags.append(tag.value.decode("utf-8"))
            return {"text": validate_text(text, language), "owner": details.owner,
                    "tags": validate_tags(tags)}
        finally:
            self.bind("SteamAPI_ISteamUGC_ReleaseQueryUGCRequest", ct.c_bool,
                      ct.c_void_p, ct.c_uint64)(self.ugc, handle)

    def update(self, item, language=None, text=None, tags=None, content=None, change_note=None):
        if text is None and tags is None and content is None:
            raise ValueError("No Workshop fields selected for update")
        if text is not None:
            if language not in LANGUAGES:
                raise ValueError("A supported language is required for a text update")
            validate_text(text, language)
        if tags is not None:
            validate_tags(tags)
        if content is not None:
            content = Path(content).resolve()
            if not content.is_dir():
                raise ValueError(f"Workshop content directory does not exist: {content}")
        handle = self.bind("SteamAPI_ISteamUGC_StartItemUpdate", ct.c_uint64,
                           ct.c_void_p, ct.c_uint32, ct.c_uint64)(self.ugc, APP_ID, item)
        if handle == INVALID_HANDLE:
            raise ValueError("Steam rejected the Workshop update")
        fields = (("SetItemUpdateLanguage", language), ("SetItemTitle", text["title"]),
                  ("SetItemDescription", text["description"])) if text is not None else ()
        for method, value in fields:
            if not self.bind("SteamAPI_ISteamUGC_" + method, ct.c_bool,
                             ct.c_void_p, ct.c_uint64, ct.c_char_p)(self.ugc, handle, value.encode("utf-8")):
                raise ValueError(f"Steam rejected {method} for {language}")
        if tags is not None:
            encoded = (ct.c_char_p * len(tags))(*(tag.encode("utf-8") for tag in tags))
            values = StringArray(encoded, len(tags))
            if not self.bind("SteamAPI_ISteamUGC_SetItemTags", ct.c_bool, ct.c_void_p,
                             ct.c_uint64, ct.POINTER(StringArray))(self.ugc, handle, ct.byref(values)):
                raise ValueError("Steam rejected the tags update")
        if content is not None:
            if not self.bind("SteamAPI_ISteamUGC_SetItemContent", ct.c_bool,
                             ct.c_void_p, ct.c_uint64, ct.c_char_p)(self.ugc, handle, str(content).encode("utf-8")):
                raise ValueError("Steam rejected the content directory")
        note = change_note.encode("utf-8") if change_note is not None else None
        call = self.bind("SteamAPI_ISteamUGC_SubmitItemUpdate", ct.c_uint64,
                         ct.c_void_p, ct.c_uint64, ct.c_char_p)(self.ugc, handle, note)
        result = self.call(call, UpdateResult, 3404, timeout=1800 if content is not None else 60)
        if result.item_id != item or result.needs_agreement:
            raise ValueError("Steam did not confirm the expected item, or requires you to accept its Workshop agreement")


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(text.encode("utf-8"))
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path, data):
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def sync(project, action="check", client_factory=SteamClient):
    if action not in ("check", "pull", "push"):
        raise ValueError(f"Unknown metadata action: {action}")
    config = load_config(project.root)
    languages = LANGUAGES if action == "pull" else tuple(config["languages"])
    item = int(config["workshop_id"])
    local = {value: config["languages"][value] for value in languages} if action != "pull" else {}
    with client_factory(project) as client:
        remote = {value: client.query(item, value) for value in (languages or ("english",))}
        snapshot = {value: remote[value]["text"] for value in languages}
        remote_tags = next(iter(remote.values()))["tags"]
        report = project.root / "work/steam-metadata/current.json"
        write_json(report, {"workshop_id": str(item), "tags": remote_tags, "languages": snapshot})
        changed = [value for value in languages if local.get(value) != snapshot[value]]
        tags_changed = set(config["tags"]) != set(remote_tags)
        if action == "check":
            print(f"tags: {'differs' if tags_changed else 'matches'}")
            if tags_changed:
                print(f"  Steam: {remote_tags}\n  local: {config['tags']}")
            for value in languages:
                print(f"{value}: {'differs' if value in changed else 'matches'}")
                if value in changed:
                    before = json.dumps(snapshot[value], ensure_ascii=False, indent=2).splitlines()
                    after = json.dumps(local[value], ensure_ascii=False, indent=2).splitlines()
                    print("\n".join(difflib.unified_diff(before, after, fromfile="Steam/" + value, tofile="local/" + value, lineterm="")))
            return {"changed": changed, "tags_changed": tags_changed, "report": report}
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        if action == "pull":
            write_json(project.root / f"work/steam-metadata/before-pull-{stamp}.json", config)
            for value in languages:
                config["languages"][value] = snapshot[value]
            config["tags"] = remote_tags
            write_config(project.root, config)
            for value in languages:
                print(f"Pulled {value}")
            print("Pulled tags")
            return {"changed": list(languages), "tags_changed": tags_changed, "report": report}
        if any(data["owner"] != client.owner for data in remote.values()):
            raise ValueError("The logged-in Steam account does not own this Workshop item")
        write_json(project.root / f"work/steam-metadata/before-push-{stamp}.json", {"workshop_id": str(item), "tags": remote_tags, "languages": snapshot})
        for value in changed:
            client.update(item, value, local[value])
            if client.query(item, value)["text"] != local[value]:
                raise ValueError(f"Steam accepted {value}, but readback differs; inspect remote state before retrying")
            print(f"Synced {value}", flush=True)
        if tags_changed:
            client.update(item, tags=config["tags"])
            if set(client.query(item, "english")["tags"]) != set(config["tags"]):
                raise ValueError("Steam accepted tags, but readback differs; inspect remote state before retrying")
            print("Synced tags", flush=True)
        if not changed and not tags_changed:
            print("All selected Steam metadata already matches")
        return {"changed": changed, "tags_changed": tags_changed, "report": report}
