"""End-to-end contracts for worksheets, clean patches and non-mutating sync."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "script"))
import build
import cli
import upstream
import workflow
from localization import (
    GAME_FIELDS, TRANSLATION_FIELDS, WORK_FIELDS, Project, inspect_translation,
    load_translation, read_csv, write_csv,
)


class WorksheetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.locale = "chinese_simplified"
        self.project = Project(self.root, self.locale)
        self.official = {"fix": "官方译文", "fill": "", "mature": "新增官方译文",
                         "second": "另一条官方译文", "other": "其他官方译文", "variable": "你好[NAME]"}
        self.write_vanilla(self.root / "vanilla", {
            self.locale: self.official,
            "chinese_traditional": {**self.official, "other": "其他官方譯文"},
            "spanish_es": {**self.official, "other": "ordenador"},
            "spanish_latam": {**self.official, "other": "computadora"},
            "japanese": self.official,
        })
        self.write_patch(self.locale, "fix.csv", [("fix", "已有修复", "原有意见")])
        self.write_patch(self.locale, "fill.csv", [
            ("second", "另一条旧补全", "官方新增文本仍漏译地点"), ("mature", "旧补全", "待比较官方译文"),
            ("fill", "仍需补全", ""), ("removed", "已移除条目", "旧意见")])
        self.sheet = workflow.work_path(self.project)

    def write_vanilla(self, folder, locales):
        catalog = {locale: {"display_name": locale, "font": "silver.ttf", "font_sizes": [16],
                            "font_offset": []} for locale in ("english", *locales)}
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "languages.json").write_text(json.dumps({"data": {"languages": catalog}}), encoding="utf-8")
        source = {key: f"English {key}" for rows in locales.values() for key in rows}
        source["variable"] = "Hello [NAME]"
        for locale, texts in {"english": source, **locales}.items():
            write_csv(folder / "languages" / locale / f"{locale}.csv", GAME_FIELDS, [
                {"Number": str(index), "Descriptor": key, "Context": "UI context", "CharLimit": "100",
                 "Text": text} for index, (key, text) in enumerate(texts.items())])
            (folder / "languages" / locale / "silver.ttf").write_bytes(b"test font")

    def write_patch(self, locale, name, rows):
        write_csv(self.root / "patch" / locale / name, TRANSLATION_FIELDS,
                  [dict(zip(TRANSLATION_FIELDS, row)) for row in rows])

    def snapshot(self, folder="patch"):
        base = self.root / folder
        return {p.relative_to(base): p.read_bytes() for p in base.rglob("*") if p.is_file()}

    def generate(self, project=None, refresh=False):
        with contextlib.redirect_stdout(io.StringIO()):
            return workflow.generate_work(project or self.project, refresh)

    def edit(self, key, **values):
        rows = read_csv(self.sheet, WORK_FIELDS)
        next(r for r in rows if r["descriptor"] == key).update(values)
        write_csv(self.sheet, WORK_FIELDS, rows)

    def save(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return workflow.save_patch(self.project)

    def test_full_worksheet_has_exact_schema_context_and_effective_reference(self):
        self.write_patch("chinese_traditional", "fix.csv", [("other", "參考修正", "參考意見")])
        self.generate()
        rows = read_csv(self.sheet, WORK_FIELDS)
        self.assertEqual(len(rows), len(self.official))
        by_key = {r["descriptor"]: r for r in rows}
        self.assertEqual(by_key["other"]["reference"], "參考修正")
        self.assertEqual(by_key["fix"]["source"], "English fix")
        self.assertEqual(by_key["fix"]["vanilla"], "官方译文")
        self.assertEqual(by_key["fix"]["patched"], "已有修复")
        self.assertEqual(by_key["fix"]["note"], "原有意见")
        self.assertIn("Character hint: 100", by_key["fix"]["context"])

    def test_reference_pairs_work_both_directions_and_unpaired_is_empty(self):
        for locale, expected in (("spanish_es", "computadora"), ("spanish_latam", "ordenador"),
                                 ("chinese_traditional", "其他官方译文"), ("japanese", "")):
            with self.subTest(locale=locale):
                project = Project(self.root, locale)
                sheet = self.generate(project)
                rows = read_csv(sheet, WORK_FIELDS)
                self.assertEqual(next(r["reference"] for r in rows if r["descriptor"] == "other"), expected)

    def test_generation_never_overwrites_unsaved_text_or_opinions(self):
        self.generate()
        self.edit("other", patched="未保存修改", note="我的意见")
        before = self.sheet.read_bytes()
        self.generate()
        self.assertEqual(self.sheet.read_bytes(), before)

    def test_explicit_refresh_rebuilds_text_and_preserves_opinions(self):
        self.generate()
        self.edit("other", patched="未保存修改", note="没有差异也能写意见")
        self.generate(refresh=True)
        self.assertEqual(list(self.sheet.parent.iterdir()), [self.sheet])
        row = next(r for r in read_csv(self.sheet, WORK_FIELDS) if r["descriptor"] == "other")
        self.assertEqual(row["patched"], self.official["other"])
        self.assertEqual(row["note"], "没有差异也能写意见")

    def test_saving_creates_clean_fixes_fills_and_removes_reverted_overrides(self):
        self.generate()
        before = self.snapshot()
        self.edit("fix", patched="官方译文", note="采用官方")
        self.edit("other", patched="新的修复", note="一个意见，包含逗号\n以及换行")
        with contextlib.redirect_stdout(io.StringIO()):
            workflow.check(self.project)
        self.assertEqual(self.snapshot(), before)
        self.save()
        data = load_translation(self.project)
        fixed = {r["descriptor"]: r for r in data["fixes"]}
        self.assertNotIn("fix", fixed)
        self.assertEqual(fixed["other"]["note"], "一个意见，包含逗号\n以及换行")
        self.assertEqual({r["descriptor"] for r in data["fills"]}, {"fill"})
        self.assertFalse(data["stale"])
        self.assertFalse(data["obsolete"])
        self.assertFalse(list((self.root / "patch").rglob("review.csv")))

    def test_unchanged_opinions_stay_in_work_and_do_not_create_fake_diffs(self):
        self.generate()
        self.edit("other", note="需要确认的意见")
        self.save()
        data = load_translation(self.project)
        self.assertNotIn("other", {r["Descriptor"] for r in data["work"]})
        self.assertIn("需要确认的意见", self.sheet.read_text(encoding="utf-8-sig"))
        self.generate(refresh=True)
        self.assertIn("需要确认的意见", self.sheet.read_text(encoding="utf-8-sig"))

    def test_missing_duplicate_unknown_rows_are_rejected_without_changing_patch(self):
        self.generate()
        original = self.sheet.read_bytes()
        for mutation in (lambda rows: rows[:-1], lambda rows: rows + [rows[0]],
                         lambda rows: [{**rows[0], "descriptor": "unknown"}] + rows[1:]):
            with self.subTest(mutation=mutation):
                self.sheet.write_bytes(original)
                self.generate(refresh=True)
                before = self.snapshot()
                write_csv(self.sheet, WORK_FIELDS, mutation(read_csv(self.sheet, WORK_FIELDS)))
                with self.assertRaises(ValueError):
                    self.save()
                self.assertEqual(self.snapshot(), before)

    def test_sorting_rows_is_allowed(self):
        self.generate()
        write_csv(self.sheet, WORK_FIELDS, list(reversed(read_csv(self.sheet, WORK_FIELDS))))
        self.save()

    def test_duplicate_official_descriptors_are_rejected(self):
        path = self.root / "vanilla/languages" / self.locale / f"{self.locale}.csv"
        rows = read_csv(path, GAME_FIELDS)
        rows[1]["Descriptor"] = rows[0]["Descriptor"]
        write_csv(path, GAME_FIELDS, rows)
        with self.assertRaisesRegex(ValueError, "duplicate Descriptor"):
            self.generate()

    def test_read_only_columns_are_protected(self):
        for column in ("source", "vanilla", "context"):
            with self.subTest(column=column):
                self.generate(refresh=True)
                self.edit("other", **{column: "擅自修改基线"})
                with self.assertRaisesRegex(ValueError, "official data"):
                    self.save()

    def test_official_update_blocks_old_worksheet_until_explicit_regeneration(self):
        self.generate()
        path = self.root / "vanilla/languages" / self.locale / f"{self.locale}.csv"
        rows = read_csv(path, GAME_FIELDS)
        rows[0]["Context"] = "Changed context"
        write_csv(path, GAME_FIELDS, rows)
        with self.assertRaisesRegex(ValueError, "official data"):
            self.save()
        self.generate(refresh=True)
        self.save()

    def test_explicit_save_uses_worksheet_without_separate_patch_snapshot(self):
        self.generate()
        self.write_patch(self.locale, "fix.csv", [("fix", "另一位使用者的修改", "意见")])
        self.save()
        data = load_translation(self.project)
        self.assertEqual(next(r["text"] for r in data["fixes"] if r["descriptor"] == "fix"), "已有修复")
        self.assertEqual(list(self.sheet.parent.iterdir()), [self.sheet])

    def test_reference_snapshot_survives_changes_in_other_language(self):
        self.generate()
        self.write_patch("chinese_traditional", "fix.csv", [("other", "新的參考", "")])
        self.save()  # A reference is advisory, not the target's editing baseline.

    def test_reference_is_advisory_and_never_creates_a_patch(self):
        self.generate()
        self.edit("other", reference="只作参考的内容")
        self.save()
        self.assertNotIn("other", {r["descriptor"] for r in load_translation(self.project)["fixes"]})

    def test_fix_requires_reason_even_when_clearing_or_promoting_fill(self):
        self.generate()
        before = self.snapshot()
        for key, text, note in [("other", "修订", ""), ("other", "", "  "),
                                ("second", "另一条旧补全", ""), ("fix", "已有修复", "..."),
                                ("fix", "已有修复", "已有修复"), ("fix", "再次修改", "\u200b")]:
            with self.subTest(key=key, text=text, note=note):
                original = self.sheet.read_bytes()
                self.edit(key, patched=text, note=note)
                issues = workflow.check(self.project)["issues"]
                self.assertIn((key, "fix_note", "error"),
                              [(i["Descriptor"], i["Code"], i["Severity"]) for i in issues])
                with self.assertRaisesRegex(ValueError, "note"):
                    self.save()
                self.assertEqual(self.snapshot(), before)
                self.sheet.write_bytes(original)

    def test_build_rejects_missing_saved_fix_note_before_writing(self):
        self.write_patch(self.locale, "fix.csv", [("fix", "修复", "")])
        metadata = self.root / "metadata"
        metadata.mkdir()
        (metadata / "meta.ini").write_text("[mod]\nname=BetterTrans\ndescription=Test\nversion=test\nauthor=Test\n")
        with self.assertRaisesRegex(ValueError, "fix: .*note"):
            build.build(self.project)
        self.assertFalse((self.root / "dist").exists())

    def test_fill_and_reverted_fix_need_no_note(self):
        self.generate()
        self.edit("fix", patched=self.official["fix"], note="")
        self.edit("fill", patched="补上空缺", note="")
        self.save()
        data = load_translation(self.project)
        self.assertNotIn("fix", {r["descriptor"] for r in data["fixes"]})
        self.assertEqual(data["fills"][0]["note"], "")

    def test_missing_placeholders_block_saving_and_preserve_files(self):
        self.generate()
        self.edit("variable", patched="漏掉变量了", note="测试占位符")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "Patches unchanged"):
            self.save()
        self.assertEqual(self.snapshot(), before)

    def test_opencc_checks_final_traditional_text_and_repeats_without_writing(self):
        self.project = Project(self.root, "chinese_traditional")
        self.sheet = self.generate()
        self.edit("fix", patched="背包裡的藥品", note="简体意见")
        self.edit("fill", patched="背包里有药品，輕松取用。")
        self.edit("second", patched="這是繁體中文", note="改用繁體字", reference="简体参考")
        before = self.snapshot(), self.snapshot("work")

        def warnings(result):
            return {i["Descriptor"]: i["Message"] for i in result["issues"] if i["Code"] == "opencc"}

        found = warnings(workflow.check(self.project))
        self.assertEqual(set(found), {"mature", "fill"})  # Includes unchanged official text.
        self.assertIn("藥品", found["fill"])
        self.assertIn("裡", found["fill"])
        self.assertIn("輕鬆", found["fill"])
        self.assertEqual(warnings(workflow.check(self.project)), found)
        self.assertEqual((self.snapshot(), self.snapshot("work")), before)
        self.assertEqual(warnings(self.save()), found)
        self.edit("fill", patched="背包裡有藥品，輕鬆取用。")
        self.edit("mature", patched="新增官方譯文", note="將官方簡體字轉為繁體")
        self.assertFalse(warnings(workflow.check(self.project)))
        self.assertEqual(warnings(inspect_translation(self.project)), found)
        self.save()
        self.assertFalse(warnings(inspect_translation(self.project)))

    def test_opencc_preserves_terms_tags_and_traditional_homographs(self):
        project = Project(self.root, "chinese_traditional")
        self.write_vanilla(self.root / "vanilla", {project.locale: {
            "names": "維克托、格里戈里、扎科夫、工作台、游標、背包、干擾",
            "text": "皇后喝乾了水。<color=红>頭髮</color> [NAME] %s",
            "mixed": "格里戈里在工作台旁。\n<color=红>电池</color>和药品",
        }})
        issues = inspect_translation(project)["issues"]
        self.assertEqual([(i["Descriptor"], i["Severity"], i["Code"]) for i in issues],
                         [("mixed", "warning", "opencc")])
        self.assertIn("電池", issues[0]["Message"])
        self.assertIn("藥品", issues[0]["Message"])
        self.assertNotIn("紅", issues[0]["Message"])

    def test_opencc_reports_mixed_phrase_in_fix_even_without_other_changes(self):
        project = Project(self.root, "chinese_traditional")
        self.write_vanilla(self.root / "vanilla", {project.locale: {"hint": "輕鬆探索"}})
        self.write_patch(project.locale, "fix.csv", [("hint", "輕松探索", "測試混用字形")])
        self.generate(project)
        output = io.StringIO()
        with patch.object(cli, "settings", return_value=project), \
                patch.object(sys, "argv", ["cli.py", "check"]), contextlib.redirect_stdout(output):
            self.assertEqual(cli.main(), 0)
        self.assertIn("OpenCC: 1 of 1", output.getvalue())
        self.assertIn("WARNING hint [opencc]", output.getvalue())
        self.assertIn("'輕松探索' -> '輕鬆探索'", output.getvalue())

    def test_opencc_missing_only_blocks_traditional_inspection(self):
        with patch.dict(sys.modules, {"opencc": None}):
            inspect_translation(self.project)
            inspect_translation(Project(self.root, "japanese"))
            with self.assertRaisesRegex(ValueError, "OpenCC.*requirements.txt"):
                inspect_translation(Project(self.root, "chinese_traditional"))

    def test_empty_patched_text_explicitly_clears_official_text(self):
        self.generate()
        self.edit("other", patched="", note="明确清除")
        self.save()
        final = load_translation(self.project)["final"]
        self.assertEqual(next(r["Text"] for r in final if r["Descriptor"] == "other"), "")

    def test_failed_second_patch_write_rolls_back_patches_without_touching_work(self):
        self.generate()
        self.edit("other", patched="未完成保存", note="核对新术语")
        before = self.snapshot()
        sheet = self.sheet.read_bytes()
        replace = workflow.os.replace
        failed = False

        def fail_once(source, target):
            nonlocal failed
            if Path(target) == self.root / "patch" / self.locale / "fill.csv" and not failed:
                failed = True
                raise OSError("simulated second-file failure")
            return replace(source, target)

        with patch.object(workflow.os, "replace", side_effect=fail_once):
            with self.assertRaises(OSError):
                self.save()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sheet.read_bytes(), sheet)

    def test_repeat_save_is_idempotent(self):
        self.generate()
        self.save()
        before = self.snapshot()
        self.save()
        self.assertEqual(self.snapshot(), before)

    def test_sync_preserves_patches_and_worksheets_byte_for_byte(self):
        self.generate()
        self.edit("other", patched="正在编辑", note="未保存")
        game = self.root / "game"
        changed = {**self.official, "fill": "官方补上了"}
        self.write_vanilla(game / "ZS_vanilla", {self.locale: changed})
        (game / "ZS_vanilla/gamedata").mkdir()
        (game / "ZS_vanilla/languages.json").replace(game / "ZS_vanilla/gamedata/languages.json")
        (self.root / "upstream.lock").write_text(json.dumps({"steam_app_id": "1782120", "steam_build_id": "1"}))
        before_patch, before_work = self.snapshot(), self.snapshot("work")
        with contextlib.redirect_stdout(io.StringIO()):
            upstream.sync(Project(self.root, self.locale, game), "2")
        self.assertEqual(self.snapshot(), before_patch)
        self.assertEqual(self.snapshot("work"), before_work)
        self.assertEqual({r["descriptor"] for r in load_translation(self.project)["stale"]},
                         {"fill", "second", "mature"})

    def test_sync_does_not_create_patch_files_for_a_new_target_language(self):
        game = self.root / "game"
        self.write_vanilla(game / "ZS_vanilla", {self.locale: self.official, "japanese": self.official})
        (game / "ZS_vanilla/gamedata").mkdir()
        (game / "ZS_vanilla/languages.json").replace(game / "ZS_vanilla/gamedata/languages.json")
        before = self.snapshot()
        with contextlib.redirect_stdout(io.StringIO()):
            upstream.sync(Project(self.root, "japanese", game), "2")
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / "patch/japanese").exists())
        self.assertFalse((self.root / "work/japanese/work.csv").exists())

    def gun_fixture(self):
        self.write_vanilla(self.root / "vanilla", {self.locale: {
            **self.official, "weapon.ec_74": "EC 74", "weapon.mod.g76_standard_stock": "G76枪托",
            "weapon.mod.g76_magazine": "G76 30发弹匣", "item.name.ec_15": "",
            "weapon.mod.ui.stock": "枪托", "weapon.type.sniper": "狙击枪"}})
        source = self.root / "vanilla/languages/english/english.csv"
        rows = read_csv(source, GAME_FIELDS)
        next(r for r in rows if r["Descriptor"] == "weapon.ec_74")["Context"] = "Weapons"
        write_csv(source, GAME_FIELDS, rows)
        self.generate()

    def test_real_names_use_standard_columns_and_do_not_change_base(self):
        self.gun_fixture()
        self.assertEqual(WORK_FIELDS, ["descriptor", "source", "vanilla", "reference", "patched", "context", "note"])
        self.edit("weapon.ec_74", patched="AK-74", note="原型 AK-74")
        self.edit("weapon.mod.ui.stock", patched="枪托栏", note="这是栏名")
        self.edit("weapon.type.sniper", patched="狙击步枪", note="类型")
        self.edit("item.name.ec_15", patched="EC 15")
        data = self.save()
        self.assertEqual([r["descriptor"] for r in data["guns"]], ["weapon.ec_74"])
        self.assertIn("item.name.ec_15", {r["descriptor"] for r in data["fills"]})
        self.assertTrue({"weapon.mod.ui.stock", "weapon.type.sniper"} <= {r["descriptor"] for r in data["fixes"]})
        self.edit("item.name.ec_15", patched="AK-15", note="原型 AK-15")
        self.save()
        self.sheet.unlink()
        self.generate()
        rows = {r["descriptor"]: r for r in read_csv(self.sheet, WORK_FIELDS)}
        self.assertEqual(rows["weapon.ec_74"]["patched"], "AK-74")
        self.assertEqual(rows["weapon.ec_74"]["note"], "原型 AK-74")
        self.assertEqual(rows["item.name.ec_15"]["patched"], "AK-15")
        self.edit("item.name.ec_15", patched="")
        self.edit("weapon.ec_74", patched="EC 74")
        self.save()
        data = load_translation(self.project)
        self.assertEqual(data["guns"], [])
        self.assertEqual(data["editable"]["item.name.ec_15"], "EC 15")

    def test_new_official_name_replaces_stale_base_without_losing_real_name(self):
        key = "weapon.ec_74"
        self.write_patch(self.locale, "fill.csv", [(key, "旧补全", "")])
        self.write_patch(self.locale, "guns.csv", [(key, "AK-74", "原型 AK-74")])
        self.gun_fixture()
        result = self.save()
        self.assertFalse(result["fills"])
        self.assertEqual(result["editable"][key], "AK-74")
        self.assertEqual(next(r["Text"] for r in result["final"] if r["Descriptor"] == key), "EC 74")

    def test_invalid_guns_never_replace_saved_patches(self):
        self.gun_fixture()
        before = self.snapshot()
        for text, note in [("AK-74 [NAME]", "多余变量"), ("AK-74", ""), (" ", "空译文")]:
            with self.subTest(text=text):
                self.edit("weapon.ec_74", patched=text, note=note)
                with self.assertRaisesRegex(ValueError, "Patches unchanged"):
                    self.save()
                self.assertEqual(before, self.snapshot())
        self.write_patch(self.locale, "guns.csv", [("removed", "旧名称", "型号"), ("other", "普通", "错误分类")])
        self.assertEqual(len([i for i in inspect_translation(self.project)["issues"] if i["Code"] == "guns"]), 2)

    def test_gun_model_numbers_can_change_but_capacity_is_checked(self):
        self.gun_fixture()
        key = "weapon.mod.g76_magazine"
        for count, expected in [(30, 0), (20, 1)]:
            self.edit(key, patched=f"G36 {count}发弹匣", note="现实型号")
            warnings = [i for i in workflow.check(self.project)["issues"]
                        if i["Code"] == "numbers" and i["Descriptor"] == key]
            self.assertEqual(len(warnings), expected)

    def test_gun_package_restores_exact_formatted_base_and_has_no_notes(self):
        key = "weapon.mod.g76_standard_stock"
        self.write_patch(self.locale, "fix.csv", [(key, "G76标准枪托", "保留现有配件修正")])
        self.gun_fixture()
        self.edit(key, patched="G36标准枪托", note="原型 G36")
        self.save()
        metadata = self.root / "metadata"
        metadata.mkdir()
        (metadata / "meta.ini").write_text("[mod]\nname=BetterTrans\ndescription=Test\nversion=test\nauthor=Test\n")
        with patch.object(build, "render_icon", side_effect=lambda source, target: target.write_bytes(b"icon")):
            folder = build.build(self.project)["packages"][0]["target"]
        for name, text in [("guns", "G36 标准枪托"), ("guns_original", "G76 标准枪托")]:
            self.assertEqual(read_csv(folder / self.locale / f"{name}.csv", ["Descriptor", "Text"]),
                             [{"Descriptor": key, "Text": text}])
        script = (folder / "init.script").read_text(encoding="utf-8")
        self.assertIn("ModApiGetVersion() >= 5", script)
        self.assertIn('LanguageAddStrings("chinese_simplified", "chinese_simplified/" + _file)', script)
        self.assertIn('EventAssignFunction("language_changed"', script)
        self.assertNotIn("-- LOAD_NAMES", script)

    def test_build_ignores_unsaved_worksheet_edits(self):
        self.generate()
        self.edit("other", patched="不应该打包的修改")
        before = self.snapshot("work")
        metadata = self.root / "metadata"
        metadata.mkdir()
        (metadata / "meta.ini").write_text("[mod]\nname=BetterTrans\ndescription=Test\nversion=test\nauthor=Test\n")
        with patch.object(build, "render_icon", side_effect=lambda source, target: target.write_bytes(b"icon")):
            result = build.build(self.project)
        final = read_csv(result["packages"][0]["target"] / f"{self.locale}.csv", GAME_FIELDS)
        self.assertEqual(next(r["Text"] for r in final if r["Descriptor"] == "other"), self.official["other"])
        self.assertEqual(self.snapshot("work"), before)

    def test_check_prints_errors_without_creating_report_files(self):
        self.generate()
        self.edit("variable", patched="遗漏变量", note="测试占位符")
        before = self.snapshot("work")
        output = io.StringIO()
        with patch.object(cli, "settings", return_value=self.project), \
                patch.object(sys, "argv", ["cli.py", "check"]), contextlib.redirect_stdout(output):
            self.assertEqual(cli.main(), 1)
        self.assertIn("variable", output.getvalue())
        self.assertEqual(self.snapshot("work"), before)
        self.assertEqual(list(self.sheet.parent.iterdir()), [self.sheet])

    def test_fix_losing_official_text_can_be_resolved_through_worksheet(self):
        path = self.root / "vanilla/languages" / self.locale / f"{self.locale}.csv"
        rows = read_csv(path, GAME_FIELDS)
        next(r for r in rows if r["Descriptor"] == "fix")["Text"] = ""
        write_csv(path, GAME_FIELDS, rows)
        self.assertTrue(inspect_translation(self.project)["invalid_fixes"])
        self.generate()
        self.save()
        data = load_translation(self.project)
        self.assertFalse(data["invalid_fixes"])
        self.assertIn("fix", {r["descriptor"] for r in data["fills"]})

    def test_old_commands_are_not_available(self):
        for command in ("review", "next", "groups", "apply"):
            with self.subTest(command=command), patch.object(sys, "argv", ["cli.py", command]), \
                    contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    cli.main()
                self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
