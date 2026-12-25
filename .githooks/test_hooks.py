"""Exercise the actual Git hooks without touching the caller's index."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from commit_msg import validate

HEADER = "descriptor,text,note\n"
JA = "patch/japanese/fix.csv"
TITLE = "translation(japanese): 逃走時の台詞で盗賊をバンディットに統一"


class Titles(unittest.TestCase):
    def test_rejected(self):
        for title, lang in [
            ("translation(fake_lang): Update", None),
            ("translation(japanese): Update", "japanese"),
            ("translation(korean): 修正", "korean"),
            ("translation(chinese_traditional): 123", "chinese_traditional"),
            ("translation(japanese): 修正", "korean"),
            ("fix: 修复错误", None), ("docs: !!!", None), ("fix(💥): x", None),
            ("fix: Update.\u200b", None), ("fix:  Update", None),
            ("fix: Update.", None), ("docs: Update ", None),
            ("feat: Add\tfeature", None), ("unknown: Update", None),
        ]:
            with self.subTest(title=title), self.assertRaises(ValueError):
                validate(title, lang)

    def test_real_titles(self):
        for lang, desc in [
            ("chinese_simplified", "将 Bandit 统一译为匪徒"),
            ("chinese_traditional", "將 Bandit 統一譯為匪徒"),
            ("korean", "수거를 넣기로 변경하고 자동 넣기 안내 수정"),
            ("japanese", "翻訳修正"),
        ]:
            title = f"translation({lang}): {desc}"
            self.assertEqual(validate(title, lang), title)


class Repository(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "core.hooksPath", str(Path(__file__).resolve().parent))
        self.git("config", "user.name", "Hook Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgSign", "false")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args, ok=True):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        result = subprocess.run(["git", *args], cwd=self.root, env=env,
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def stage(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode())
        self.git("add", "--", path)
        return file

    def reject(self, title, reason):
        result = self.git("commit", "-m", title, ok=False)
        self.assertIn(reason, result.stderr)

    def test_partial_staging_and_scope(self):
        file = self.stage(JA, '\ufeff' + HEADER + 'a,"one,\ntwo",restore line break\nb,,clear misleading label\n')
        file.write_bytes(b"invalid")
        self.reject("fix: Update", "translation(japanese)")
        self.reject("translation(korean): 번역 수정", "translation(japanese)")
        self.git("commit", "-m", TITLE)
        self.assertIn("one,", self.git("show", "HEAD:"+JA).stdout)
        self.git("add", JA)
        file.write_bytes(HEADER.encode())
        self.reject(TITLE, "header")

    def test_mixed_and_renamed(self):
        self.stage(JA, HEADER)
        self.stage("upstream.lock", "lock")
        self.reject(TITLE, "separately")
        self.git("commit", "-m", TITLE, "--", JA)
        self.git("commit", "-m", "chore: Update lock")
        (self.root / "patch/korean").mkdir()
        self.git("mv", JA, "patch/korean/fix.csv")
        self.reject(TITLE, "each language")

    def test_duplicate_across_unstaged_partner_and_deletion(self):
        self.stage(JA, HEADER + "a,one,fix typo\n")
        self.git("commit", "-m", TITLE)
        self.stage("patch/japanese/fill.csv", HEADER + "a,two,\n")
        (self.root / JA).write_bytes(HEADER.encode())
        self.reject(TITLE, "duplicate")
        self.git("add", JA)
        self.git("commit", "-m", TITLE)
        self.git("rm", JA)
        self.git("commit", "-m", TITLE)

    def test_guns_may_overlap_base_but_not_each_other(self):
        self.stage(JA, HEADER + "a,base,fix typo\n")
        guns = "patch/japanese/guns.csv"
        self.stage(guns, HEADER + "a,optional,model name\n")
        self.git("commit", "-m", TITLE)
        self.stage(guns, HEADER + "a,optional,model name\na,other,model name\n")
        self.reject(TITLE, "duplicate")
        self.stage(guns, HEADER + "a,optional,\n")
        self.reject(TITLE, "weapon mapping")

    def test_fix_reason_uses_staged_bytes(self):
        for note in ("", "  ", "\u200b", "...", "123", "one", "key"):
            with self.subTest(note=note):
                file = self.stage(JA, HEADER + f"key,one,{note}\n")
                file.write_text(HEADER + "key,one,fix typo\n", encoding="utf-8")
                self.reject(TITLE, "explain the fix in note")
        self.git("add", JA)
        self.git("commit", "-m", TITLE)
        self.stage(JA, HEADER + 'key,two,"restore missing word, match label"\n')
        self.git("commit", "-m", TITLE)

    def test_fill_does_not_require_note(self):
        self.stage("patch/japanese/fill.csv", HEADER + "a,one,\n")
        self.git("commit", "-m", TITLE)

    def test_invalid_patch(self):
        for row, error in [("a,x,fix typo\na,y,clarify", "duplicate"), (" ,x,", "descriptor"),
                           ("a,x", "three fields"), ('a,"oops,', "Invalid staged")]:
            self.stage(JA, HEADER + row)
            self.reject(TITLE, error)
        self.stage("patch/fake_lang/fix.csv", HEADER)
        self.reject(TITLE, "official_language_id")

    def test_normalization_and_warning(self):
        self.stage("patch/chinese_traditional/fill.csv", HEADER)
        result = self.git("commit", "-m", "translation(chinese_traditional)：  修正译文",
                          "-m", "Body：  preserved.")
        self.assertIn("Warning", result.stderr)
        self.assertEqual(self.git("log", "-1", "--format=%B").stdout.strip(),
                         "translation(chinese_traditional): 修正译文\n\nBody：  preserved.")


if __name__ == "__main__":
    unittest.main()
