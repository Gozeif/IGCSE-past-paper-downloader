"""Tests of excluding files. Run with: python -m unittest discover tests"""
import builtins
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bs4 import BeautifulSoup  # noqa: E402

import config  # noqa: E402
import main  # noqa: E402
import providers  # noqa: E402
from providers import dynamicpapers  # noqa: E402
from providers import papers as paperlib  # noqa: E402

NAMES = ["0510_s23_qp_21.pdf", "0510_s23_sf_31.mp3", "0510_s23_qp_31.pdf",
         "0510_w23_sf_31.mp3", "0510_m23_qp_32.pdf", "0510_s23_gt.pdf"]
AQA_AUDIO = "9280-L-CD-InternationalEnglish-G-7Nov19-07-00-GMT.mp3"


def papers(names):
    found = [paperlib.parse_paper("https://example.com/" + n, "")
             for n in names]
    return {p["name"]: p for p in found}


def ask(*answers):
    """The exclusions from the real prompts"""
    answers = iter(("0510", "2023", "2023") + answers)
    with mock.patch.object(builtins, "input", lambda prompt: next(answers)):
        return main.get_data_from_user()[3]


class Exclude(unittest.TestCase):
    def removed(self, *answers, names=NAMES):
        with mock.patch.object(config, "BANNED_PAPER_TYPES", []):
            found = papers(names)
            return set(found) - set(main.filter_papers(found, ask(*answers)))

    def test_type_at_the_prompt(self):
        self.assertEqual(self.removed("yes", "yes", "sf", "no", "no"),
                         {"0510_s23_sf_31"})
        self.assertEqual(self.removed("y", "Y", "SF", "no", "y", "sf"),
                         {"0510_s23_sf_31", "0510_w23_sf_31"})

    def test_paper_numbers_with_any_separator(self):
        for codes in ("21 31", "21,31", "21, 31", " 21 , 31, "):
            with self.subTest(codes):
                self.assertEqual(
                    self.removed("yes", "yes", codes, "no", "no"),
                    {"0510_s23_qp_21", "0510_s23_qp_31", "0510_s23_sf_31"})

    def test_no(self):
        self.assertEqual(self.removed("no"), set())

    def test_audio_of_other_boards_is_sf(self):
        self.assertEqual(
            self.removed("yes", "no", "no", "yes", "sf", names=[AQA_AUDIO]),
            {AQA_AUDIO[:-4]})
        paper = papers([AQA_AUDIO])[AQA_AUDIO[:-4]]
        self.assertEqual(paper["folder"], config.AUDIO_FOLDER)

    def test_audio_on_dynamicpapers_paper_pages_is_sf(self):
        page = BeautifulSoup("""<main>
            <a href="https://dynamicpapers.com/paper/2023/10/0510_s23_su_31/">
            x</a></main>""", "html.parser")
        with mock.patch.object(dynamicpapers, "get_page",
                               return_value=page):
            found = providers.get("dynamicpapers").get_papers(
                {"url": "https://dynamicpapers.com/x/"}, 2023, 2023)
        paper = found["0510_s23_su_31"]
        self.assertEqual((paper["type"], paper["ext"]), ("sf", ".mp3"))

    def test_warning_for_codes_that_match_nothing(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main.warn_unmatched(papers(NAMES), ask(
                "yes", "yes", "sf 21 99", "no", "no"))
        self.assertEqual(output.getvalue(), "Note: no summer files match 99, "
                         "so excluding that did nothing\n")

    def test_skip_types(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(config, "BANNED_PAPER_TYPES", []), \
                mock.patch.object(config, "SETTINGS_FILE",
                                  os.path.join(folder, "settings.txt")):
            for value, expected in {"ir gt sf": ["ir", "gt", "sf"],
                                    "SF, gt,ir": ["sf", "gt", "ir"],
                                    "": []}.items():
                with open(config.SETTINGS_FILE, "w",
                          encoding="utf-8") as file:
                    file.write("[settings]\nskip_types = " + value + "\n")
                main.load_settings()
                self.assertEqual(config.BANNED_PAPER_TYPES, expected)


if __name__ == "__main__":
    unittest.main()
