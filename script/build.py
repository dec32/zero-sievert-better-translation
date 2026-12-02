"""Build language mod artifacts and install them into a managed game folder."""
import json
from pathlib import Path
import shutil
import struct
import zlib

from localization import GAME_FIELDS, inspect_translation, read_json, save_report, write_csv


def icon():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    pixels = b"".join(b"\0" + b"".join(bytes((50, 180, 140)) if 12 <= x < 52 and 12 <= y < 52 else bytes((22, 30, 38)) for x in range(64)) for y in range(64))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def build(project):
    locale = project.locale
    data = inspect_translation(project)
    report = save_report(project, data)
    if report["errors"]:
        raise ValueError("Build stopped before modifying the mod; fix errors listed in issues.csv")
    vanilla, rendered = data["official"], data["final"]
    font_config = read_json(project.root / "vanilla/languages.json")["data"]["languages"][locale]
    font = project.root / "vanilla/languages" / locale / Path(font_config["font"]).name
    if not font.is_file():
        raise ValueError(f"Font missing: {font}")
    target = project.root / "dist" / locale
    target.mkdir(parents=True, exist_ok=True)
    if rendered == vanilla:
        shutil.copyfile(project.root / "vanilla/languages" / locale / f"{locale}.csv", target / f"{locale}.csv")
    else:
        write_csv(target / f"{locale}.csv", GAME_FIELDS, rendered)
    font_name = "font" + font.suffix
    shutil.copyfile(font, target / font_name)
    lid = json.dumps("zsbt_" + locale.replace("-", "_"))
    offsets = ",".join("{x:%s,y:%s,linebreak_height:%s}" % (o["x"], o["y"], o["linebreak_height"]) for o in font_config["font_offset"])
    script = f'LanguageCreate({lid},{json.dumps(project.name, ensure_ascii=False)},"{locale}.csv","{font_name}")\n'
    script += f'LanguageSetFontSizes({lid},{json.dumps(font_config["font_sizes"])})\n'
    script += f'LanguageSetFontOffsets({lid},[{offsets}])\n'
    (target / "init.script").write_text(script, encoding="utf-8")
    (target / "meta.ini").write_text(f'[mod]\nname=ZSBT_{locale}\ndescription=Better translation for {locale}\nversion=v0.1.0\nauthor=zero-sievert-better-translation contributors\ntags=language,translation\n[leave blank]\n', encoding="utf-8")
    (target / "icon.png").write_bytes(icon())
    return {"data": data, "target": target}


def install(project):
    locale, game = project.locale, project.game
    if game is None:
        raise ValueError("Set GAME_DIR in .env to install the mod")
    source = project.root / "dist" / locale
    target = game / "Mods" / f"ZSBT_{locale}"
    if target.exists() and not (target / ".zsbt-managed").exists():
        raise ValueError(f"Refusing to overwrite an unowned folder: {target}")
    result = build(project)
    target.mkdir(parents=True, exist_ok=True)
    for path in source.iterdir():
        if path.is_file():
            shutil.copyfile(path, target / path.name)
    (target / ".zsbt-managed").write_text("Managed by zero-sievert-better-translation\n", encoding="utf-8")
    return {**result, "installed": target}
