"""Tests of the rename operation. Run with: python -m unittest discover tests"""
import builtins
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
import main  # noqa: E402
import rename  # noqa: E402

SCHEME = "{code}_{type}_{skill}_{month}{yy}"
ESL = "InternationalEnglishasaSecondLanguage-G"
# Real names of 9280 files -> their name with SCHEME
QP, MS, IN, AUDIO, QR = ("question_papers", "mark_scheme", "inserts", "audio",
                         "transcripts")
REAL = {
    (AUDIO, "2019_9280-L-CD-" + ESL + "-7Nov19-07-00-GMT.mp3"):
        "9280_Audio_Listening_Nov19",
    (QP, "2019_9280-L-QP-" + ESL + "-7Nov19-07-00-GMT.pdf"):
        "9280_QP_Listening_Nov19",
    (QP, "2019_9280-R-QP-" + ESL + "-7Nov19-07-00-GMT.pdf"):
        "9280_QP_Reading_Nov19",
    (QP, "2019_9280-W-QP-" + ESL + "-5Nov19-07-00-GMT.pdf"):
        "9280_QP_Writing_Nov19",
    (IN, "2019_AQA-9280-Paper-S-Speaking-IN-Teachers-Booklet-JUN19.pdf"):
        "9280_IN_Speaking_Jun19",
    (IN, "2019_AQA-9280-Paper-S-Speaking-IN-Teachers-Booklet-NOV19.pdf"):
        "9280_IN_Speaking_Nov19",
    (MS, "2019_AQA-9280-Paper-S-Speaking-MS-JUN19.pdf"):
        "9280_MS_Speaking_Jun19",
    (MS, "2019_AQA-9280-Paper-S-Speaking-MS-NOV19.pdf"):
        "9280_MS_Speaking_Nov19",
    (MS, "2019_AQA-9280_L-W-MS-Nov19.pdf"): "9280_MS_Listening_Nov19",
    (MS, "2019_AQA-9280_R-W-MS-Nov19.pdf"): "9280_MS_Reading_Nov19",
    (MS, "2019_AQA-9280_W-W-MS-Nov19.pdf"): "9280_MS_Writing_Nov19",
    (MS, "2019_int-gcse-esl-listening-mark-scheme-Jun19.pdf"):
        "9280_MS_Listening_Jun19",
    (QP, "2019_int-gcse-esl-listening-question-paper-Jun19.pdf"):
        "9280_QP_Listening_Jun19",
    (QR, "2019_int-gcse-esl-listening-transcript-Jun19.pdf"):
        "9280_Transcript_Listening_Jun19",
    (MS, "2019_int-gcse-esl-reading-mark-scheme-Jun19.pdf"):
        "9280_MS_Reading_Jun19",
    (QP, "2019_int-gcse-esl-reading-question-paper-Jun19.pdf"):
        "9280_QP_Reading_Jun19",
    (MS, "2019_int-gcse-esl-writing-mark-scheme-Jun19.pdf"):
        "9280_MS_Writing_Jun19",
    (QP, "2019_int-gcse-esl-writing-question-paper-Jun19_1.42.pdf"):
        "9280_QP_Writing_Jun19",
    (QP, "2020_9280-L-QP-" + ESL + "-3Nov20-07-00-GMT-1.pdf"):
        "9280_QP_Listening_Nov20",
    (QP, "2020_9280-R-QP-" + ESL + "-3Nov20-07-00-GMT-1.pdf"):
        "9280_QP_Reading_Nov20",
    (QP, "2020_9280-W-QP-" + ESL + "-11Nov20-07-00-GMT-1.pdf"):
        "9280_QP_Writing_Nov20",
    (MS, "2020_AQA-9280-Paper-W-Writing-MS-NOV20.pdf"):
        "9280_MS_Writing_Nov20",
    (AUDIO, "2020_Extra_2020_November_IGCSE_ESL_9280_L.mp3"):
        "9280_Audio_Listening_Nov20",
    (AUDIO, "2021_9280-L-" + ESL + "-2Nov21-07-00-GMT-Untracked.mp3"):
        "9280_Audio_Listening_Nov21",
    (QP, "2021_9280-L-QP-" + ESL + "-2Nov21-07-00-GMT.pdf"):
        "9280_QP_Listening_Nov21",
    (QP, "2021_9280-R-QP-" + ESL + "-2Nov21-07-00-GMT.pdf"):
        "9280_QP_Reading_Nov21",
    (QP, "2021_9280-W-QP-" + ESL + "-10Nov21-07-00-GMT.pdf"):
        "9280_QP_Writing_Nov21",
    (MS, "2021_AQA-9280-Paper-S-Speaking-MS-NOV21.pdf"):
        "9280_MS_Speaking_Nov21",
    (MS, "2021_AQA-9280-W-Final-MS-Nov21-v1.pdf"): "9280_MS_Writing_Nov21",
    (MS, "2021_AQA-9280_L-Final-MS-Nov21-v1.pdf"): "9280_MS_Listening_Nov21",
    (MS, "2021_AQA-9280_R-Final-MS-Nov21-v1.pdf"): "9280_MS_Reading_Nov21",
}
FIRST = "2019_9280-L-QP-" + ESL + "-7Nov19-07-00-GMT.pdf"


def read(name, folder=QP, subject="9280"):
    return rename.read_parts(name, folder, subject, config.LABELS)


class ReadingNames(unittest.TestCase):
    def check(self, values, **expected):
        self.assertEqual({k: values[k] for k in expected}, expected)

    def test_real_9280_names(self):
        for (folder, name), expected in REAL.items():
            with self.subTest(name):
                self.assertEqual(rename.apply_scheme(
                    SCHEME, read(name, folder)), expected)

    def test_names_edited_by_hand(self):
        for name, expected in {
                "9280_Listening_QP_Nov19-07-00-GMT.pdf":
                    "9280_QP_Listening_Nov19",
                "9280_R-QP_Nov20-07-00-GMT-1.pdf": "9280_QP_Reading_Nov20",
                "9280_W-QP_0Nov21-07-00-GMT.pdf": "9280_QP_Writing_Nov21",
        }.items():
            self.assertEqual(rename.apply_scheme(SCHEME, read(name)),
                             expected)

    def test_cie(self):
        self.check(read("2024_0580_s24_qp_12.pdf", QP, "0580"),
                   code="0580", type="QP", paper="12", skill=None,
                   month="Jun", mm="06", yy="24", year="2024",
                   original="2024_0580_s24_qp_12")
        self.check(read("2024_0580_m24_ms_12.pdf", MS, "0580"),
                   month="Mar", type="MS")
        self.check(read("2024_0510_w24_sf_21.mp3", AUDIO, "0510"),
                   month="Nov", type="Audio", paper="21")
        self.check(read("2024_0580_s24_gt.pdf", "grade_thresholds", "0580"),
                   paper=None, type="GT")
        self.check(read("2025_0580_y25_sp_1.pdf", "specimens", "0580"),
                   month=None, year="2025")

    def test_edexcel(self):
        self.check(read("2019_4MA1_1H_que_20190521.pdf", QP, "4MA1"),
                   code="4MA1", type="QP", paper="1H", month="May", yy="19")
        self.check(read("2024_4bi1-1b-rms-20240815.pdf", MS, "edexcel_bio"),
                   code="4BI1", type="MS", paper="1B", month="Aug")

    def test_other_aqa_and_ocr(self):
        self.check(read("2019_AQA-83001H-QP-JUN19.pdf", QP, "8300"),
                   code="8300", paper="1H", skill=None, month="Jun")
        self.check(read("2019_AQA-83001H-QP-JUN19.pdf", QP, "aqa_maths"),
                   code="8300", paper="1H")
        self.check(read("2026_AQA-9630-Unit-5-PH05-IN-JUN26.pdf", IN,
                        "9630"), type="IN", paper="5", month="Jun")
        self.check(read("2024_2024-unit1-2024-06-PH01-qp.pdf", QP, "9630"),
                   paper="1", mm="06", year="2024")

    def test_unknown_parts_are_not_guessed(self):
        self.check(read("2022_something.pdf", "other", "ocr_history"),
                   code=None, type=None, paper=None, skill=None, month=None,
                   year="2022")

    def test_original_has_no_periods(self):
        self.check(read("2019_paper_1.42.pdf"), original="2019_paper_1_42")


class Schemes(unittest.TestCase):
    def test_problems(self):
        ok = {"code", "type", "month", "yy", "original"}
        for scheme, expected in {
                "{code}_{type}.{yy}": "periods",
                "{code}_{type}.pdf": "periods",
                "{code}/{type}": "can't contain /",
                "{cod}": "Did you mean {code}?",
                "{skill}": "{skill} isn't applicable to 0580",
                "{code": "Each part needs",
                "papers": "at least one part",
                "": "at least one part",
        }.items():
            with self.subTest(scheme):
                self.assertIn(expected,
                              rename.scheme_problem(scheme, "0580", ok))
        self.assertIsNone(rename.scheme_problem("{Code} {type}", "0580", ok))


class Flow(unittest.TestCase):
    """The whole operation on dummy files, answering the prompts"""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        self.base = os.path.join(self.root, "IGCSE downloads", "9280")
        for name, value in {
                "BASE_DIR": self.root,
                "DATA_FOLDER": os.path.join(self.root, "IGCSE downloads"),
                "SETTINGS_FILE": os.path.join(self.root, "settings.txt"),
                "LABELS": dict(config.LABELS), "SUBJECT_LABELS": {},
                "RENAME_SCHEMES": {}}.items():
            patch = mock.patch.object(config, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        with open(config.SETTINGS_FILE, "w", encoding="utf-8") as file:
            file.write(config.SETTINGS_TEMPLATE)

    def add(self, folder, name, text=None):
        os.makedirs(os.path.join(self.base, folder), exist_ok=True)
        with open(os.path.join(self.base, folder, name), "w",
                  encoding="utf-8") as file:
            file.write(text or name)

    def tree(self):
        """{(folder, name): content}"""
        found = {}
        for folder in os.listdir(self.base):
            path = os.path.join(self.base, folder)
            if os.path.isdir(path):
                for name in os.listdir(path):
                    with open(os.path.join(path, name),
                              encoding="utf-8") as file:
                        found[folder, name] = file.read()
        return found

    def run_main(self, *answers):
        answers = iter(answers)
        output = io.StringIO()

        def fake_input(prompt=""):
            answer = next(answers)
            print(prompt + answer)
            return answer
        with mock.patch.object(builtins, "input", fake_input), \
                contextlib.redirect_stdout(output):
            main.main()
        self.assertEqual(list(answers), [])
        return output.getvalue()

    def test_rename_then_undo(self):
        for folder, name in REAL:
            self.add(folder, name)
        before = self.tree()
        output = self.run_main("rename", "9280", "4", SCHEME, "yes", "yes")
        self.assertNotIn(".pdf", output)
        self.assertNotIn(".mp3", output)
        self.assertIn("{paper}     not applicable", output)
        self.assertEqual(self.tree(), {
            (folder, new + os.path.splitext(old)[1]): old
            for (folder, old), new in REAL.items()})

        with open(config.SETTINGS_FILE, encoding="utf-8") as file:
            self.assertIn("9280 = " + SCHEME, file.read())
        # renaming again reads the original names, so nothing is lost
        self.run_main("rename", "9280", "rename", "4", "{skill} {yy} {type}",
                      "yes", "yes")
        self.run_main("rename", "9280", "rename", "5", "{original}", "yes",
                      "yes")
        self.run_main("rename", "9280", "undo", "yes")
        self.assertEqual(self.tree(), before)
        self.assertFalse(os.path.exists(
            os.path.join(self.base, rename.LOG_FILE)))

    def test_saying_no_changes_nothing(self):
        self.add(QP, FIRST)
        before = self.tree()
        self.run_main("rename", "9280", "1", "no")
        self.assertEqual(self.tree(), before)

    def test_last_scheme_is_offered_first(self):
        self.add(QP, FIRST)
        self.run_main("rename", "9280", "4", "{skill}-{yy}", "yes", "yes")
        self.run_main("rename", "9280", "undo", "yes")
        output = self.run_main("rename", "9280", "", "yes")
        self.assertIn("[1] Listening-19   (last used)", output)
        self.assertIn((QP, "Listening-19.pdf"), self.tree())

    def test_duplicates_and_missing_parts_are_left_alone(self):
        self.add(QP, FIRST)
        self.add(QP, FIRST.replace("-L-", "-R-"))
        self.add(MS, "2019_AQA-9280_L-W-MS-Nov19.pdf")
        self.add(MS, "2019_AQA-9280_mystery.pdf")
        output = self.run_main("rename", "9280", "4", "{type}_{month}",
                               "yes", "yes")
        self.assertIn("2 files would be called QP_Nov", output)
        self.assertIn("no {month} found", output)
        self.assertIn("Renamed 1 file(s)", output)
        self.assertEqual(len(self.tree()), 4)

    def test_existing_file_is_not_overwritten(self):
        self.add(QP, FIRST)
        self.add(QP, "QP_Listening_Nov.pdf", "mine")
        output = self.run_main("rename", "9280", "4",
                               "{type}_{skill}_{month}", "yes")
        self.assertIn("another file is already called QP_Listening_Nov", output)
        self.assertEqual(self.tree()[QP, "QP_Listening_Nov.pdf"], "mine")
        self.assertIn((QP, FIRST), self.tree())

    def test_downloaded_again(self):
        self.add(QP, FIRST, "old")
        self.run_main("rename", "9280", "4", SCHEME, "yes", "yes")
        self.add(QP, FIRST, "new")
        output = self.run_main("rename", "9280", "rename", "1", "yes")
        self.assertIn("replaces the earlier copy", output)
        self.assertEqual(self.tree(),
                         {(QP, "9280_QP_Listening_Nov19.pdf"): "new"})
        # ... also when the scheme changed in between
        self.add(QP, FIRST, "newer")
        self.run_main("rename", "9280", "rename", "4", "{skill}", "yes",
                      "yes")
        self.assertEqual(self.tree(), {(QP, "Listening.pdf"): "newer"})
        self.run_main("rename", "9280", "undo", "yes")
        self.assertEqual(self.tree(), {(QP, FIRST): "newer"})

    def test_file_in_use(self):
        self.add(QP, FIRST)
        self.add(QP, FIRST.replace("-L-", "-R-"))
        real = os.replace

        def replace(source, target):
            if "-R-" in source:
                raise PermissionError(13, "in use")
            real(source, target)
        with mock.patch.object(os, "replace", replace):
            output = self.run_main("rename", "9280", "4", SCHEME, "yes",
                                   "yes")
        self.assertIn("(in use)", output)
        self.assertIn("Renamed 1 file(s)", output)
        self.run_main("rename", "9280", "undo", "yes")
        self.assertIn((QP, FIRST), self.tree())

    def test_labels(self):
        with open(config.SETTINGS_FILE, "a", encoding="utf-8") as file:
            file.write("\n[labels 9280]\nL = Lis\nMS = Mark Scheme\n")
        self.add(MS, "2019_AQA-9280_L-W-MS-Nov19.pdf")
        self.run_main("rename", "9280", "4", "{type} {skill}", "yes", "yes")
        self.assertEqual(list(self.tree()), [(MS, "Mark Scheme Lis.pdf")])

    def test_bad_label(self):
        with open(config.SETTINGS_FILE, "a", encoding="utf-8") as file:
            file.write("\n[labels 9280]\nL = List.\n")
        with self.assertRaisesRegex(ValueError, "L = List.*periods"):
            self.run_main()

    def test_settings_from_an_older_version(self):
        with open(config.SETTINGS_FILE, "w", encoding="utf-8") as file:
            file.write("# mine\n[settings]\ntimeout = 60\n")
        self.add(QP, FIRST)
        self.run_main("rename", "9280", "1", "yes")
        with open(config.SETTINGS_FILE, encoding="utf-8") as file:
            self.assertEqual(file.read(), "# mine\n[settings]\ntimeout = 60\n"
                             "\n[rename_schemes]\n9280 = {code}_{type}_"
                             "{skill}_{month}{yy}\n")

    def test_nothing_downloaded(self):
        with self.assertRaisesRegex(Exception, "Nothing downloaded"):
            self.run_main("rename", "1234")


if __name__ == "__main__":
    unittest.main()
