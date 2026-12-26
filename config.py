"""Configurations For IGCSE Past Papers Downloader"""
import os
import sys
from dotenv import load_dotenv

# Shown when the program starts. Release builds replace it with the version
# from the release tag (see .github/workflows/build-exe.yml).
VERSION = "3.3"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}

# --- dynamicpapers.com ------------------------------------------------
SITE_URL = "https://dynamicpapers.com/"
POSTPASS_URL = "https://dynamicpapers.com/wp-login.php?action=postpass"
# The site's own subject search (the search box on its home page)
SEARCH_URL = "https://dynamicpapers.com/wp-json/dp/v1/find"
TIMEOUT = 60

# Menu links under these paths are treated as subjects, labelled by board
BOARD_PATHS = {
    "CIE": "/past-papers/cambridge-past-papers/",
    "AQA": "/past-papers/past-papers-aqa/",
    "Edexcel": "/past-papers/edexcel-past-papers/",
    "Edexcel (recent)": "/edexcel-recent-papers/",
    "OCR": "/past-papers/past-papers-ocr/",
}

# Edexcel subject names carry no codes, so each code maps to the exact name(s)
# of that subject (compared in lower case) in the International GCSE section
# of each website. Not needed for dynamicpapers.com when its search answers. A code whose
# subject has no page on the site just reports "Invalid Paper Code". Add your
# own lines as needed.
EDEXCEL_CODES = {
    "4AA1": ["arabic", "arabic (first language)"],                              # Arabic (First Language)
    "4AC1": ["accounting"],
    "4BI1": ["biology"],
    "4BS1": ["business"],
    "4CH1": ["chemistry"],
    "4CP1": ["computer science"],
    "4EA1": ["english language a"],
    "4EB1": ["english language b"],
    "4EC1": ["economics"],
    "4ES0": ["english as a second language",
             "english as a second language (esl)"],
    "4ES1": ["english as a second language",
             "english as a second language (esl)"],
    "4ET1": ["english literature"],
    "4FR1": ["french"],
    "4GE1": ["geography"],
    "4HB1": ["human biology"],
    "4IT1": ["ict", "information communication technology (ict)",
             "information and communication technology"],
    "4MA1": ["maths", "mathematics a"],                               # Mathematics A
    "4MB1": ["mathematics b"],
    "4PH1": ["physics"],
    "4PM0": ["further pure mathematics"],
    "4PM1": ["further pure mathematics"],
    "4SP1": ["spanish"],
}
# Folder of the script, or of the .exe when built with PyInstaller
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, ".env"))

# Subject pages are password protected. Set the DYNAMICPAPERS_PASSWORD
# environment variable or put the password in settings.txt; if neither is
# set the program gets the free password the site hands out on its locked
# pages (AUTO_PASSWORD), or asks you for it.
SITE_PASSWORD = os.environ.get("DYNAMICPAPERS_PASSWORD")
AUTO_PASSWORD = True

# --- Websites -----------------------------------------------------------
# Which website to download from: "auto" or one of dynamicpapers,
# papacambridge, xtremepapers. "auto" tries the websites in PROVIDER_ORDER
# until one has the subject. Either way, a file that fails to download is
# fetched from another website when that website has the same file.
PROVIDER = "auto"
PROVIDER_ORDER = ["dynamicpapers", "papacambridge", "xtremepapers"]

# --- Folders / files ----------------------------------------------------
DATA_FOLDER = os.path.join(BASE_DIR, "IGCSE downloads")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.txt")
MARK_SCHEME_FOLDER = "mark_scheme"
QUESTION_PAPERS_FOLDER = "question_papers"
AUDIO_FOLDER = "audio"
OTHER_FOLDER = "other"
# Folder for each kind of file, by its type code (the "qp" in
# 0580_s24_qp_12.pdf). Only question_papers is merged. Audio files go to
# AUDIO_FOLDER whatever their code; codes not listed here go to OTHER_FOLDER.
TYPE_FOLDERS = {
    "qp": QUESTION_PAPERS_FOLDER,
    "ms": MARK_SCHEME_FOLDER,
    "in": "inserts",                    # inserts, resource booklets
    "qr": "transcripts",                # listening transcripts
    "ts": "transcripts",
    "qt": "transcripts",
    "tn": "speaking",                   # speaking test teacher's notes
    "rp": "speaking",                   # speaking test role-play cards
    "ci": "confidential_instructions",  # practical / exam setup
    "ir": "confidential_instructions",
    "pm": "pre_release",                # pre-release material
    "er": "examiner_reports",
    "pef": "examiner_reports",          # Edexcel examiner feedback
    "gt": "grade_thresholds",
    "sp": "specimens",                  # specimen paper, mark scheme, insert
    "sm": "specimens",
    "si": "specimens",
}
# Downloaded besides PDFs: listening audio
AUDIO_EXTENSIONS = (".mp3", ".m4a", ".wav", ".ogg")
MERGED_FOLDER = "MERGED"
MERGED_FILE = "merged.pdf"
MERGED_TEMP_FILE = "merged_temp.pdf"
REMOVE_BLANK_PAGES = True
# Tries per file: a dropped connection is retried, continuing where it
# stopped, waiting 2, 4, 8, ... seconds between tries
DOWNLOAD_ATTEMPTS = 5
# Seconds to pause after each downloaded file, to go easy on the website
# when downloading a big batch (skipped files don't pause)
DELAY_BETWEEN_FILES = 1.0
DEBUG_HTML_FILE = os.path.join(BASE_DIR, "debug_page.html")

# --- Filtering ----------------------------------------------------------
# File-name types that are skipped (examiner reports, grade thresholds, ...)
BANNED_PAPER_TYPES = ["ir", "gt", "er", "pef"]
SEASONS = ["summer", "mid-year(march)", "winter"]

# --- Renaming -----------------------------------------------------------
# Words used in new file names for skill letters (the L in 9280-L-QP) and type
# codes. settings.txt can change them, for all subjects or for one.
LABELS = {
    "L": "Listening",
    "R": "Reading",
    "W": "Writing",
    "S": "Speaking",
    "AUDIO": "Audio",
    "QR": "Transcript",
}
SUBJECT_LABELS = {}     # {subject folder in lower case: {code: word}}
RENAME_SCHEMES = {}     # {subject folder in lower case: last used scheme}

# --- Prompts ------------------------------------------------------------
PROMPT_FOR_CODE = ("Paper Code (e.g. 0580, 9709, 9280, 4MA1 - or a name like "
                   "'edexcel maths'): ")
PROMPT_FOR_FILTER = (
    "Do you want to exclude certain papers or types of file (yes or no): ")
PROMPT_FOR_FILTER_IN_SEASON = (
    "Do you want to exclude any in {} (yes or no): ")
PROMPT_FOR_PAPER_CODE = (
    "Which to exclude (paper numbers like 51 52, or types like sf for "
    "listening audio): ")
PROMPT_FOR_PROVIDER = "Website (number or name, or Enter for {}): "
PROMPT_OPERATION = (
    "Do You Want To Download, Merge Or Rename Past Papers "
    "(download, merge or rename): ")

SETTINGS_TEMPLATE = """\
# IGCSE Past Paper Downloader - settings
# Lines starting with # are comments. Save this file after editing it.

[settings]
# Password for dynamicpapers.com. Leave empty to use the free password the
# site hands out (see auto_password), or to be asked when it is needed.
password =

# Get the site's free password automatically when none is set (yes or no)
auto_password = yes

# Which website to download from: auto, dynamicpapers, papacambridge or
# xtremepapers. You can still pick another one each time you download.
# auto tries the websites in the order of provider_order until one has the
# subject. dynamicpapers has CIE, Edexcel, AQA and OCR; papacambridge has
# CIE; xtremepapers has CIE and Edexcel.
provider = auto
provider_order = dynamicpapers papacambridge xtremepapers

# Where papers are saved. A plain name is created next to the program.
downloads_folder = IGCSE downloads

# File types that are never downloaded, separated by spaces or commas. Leave empty to
# download everything. Common ones: er examiner reports, gt grade thresholds,
# pef Edexcel examiner feedback, ir/ci confidential instructions, sf listening
# audio (large files), qr transcripts, in inserts, tn/rp speaking tests.
skip_types = ir gt er pef

# Remove "BLANK PAGE" pages from downloaded and merged PDFs (yes or no)
remove_blank_pages = yes

# Seconds to wait for the site before giving up on a request
timeout = 60

# How many times to try each file when the connection drops. Each retry
# continues where the last one stopped.
download_attempts = 5

# Seconds to pause after each downloaded file, to go easy on the website
# when downloading many files. Raise it if a website keeps refusing you.
delay_between_files = 1

# Words that "rename" uses for the letters and codes in file names. Type codes
# work too, e.g. MS = Mark Scheme. For words that only apply to one subject,
# add a section named after it, e.g. [labels 9280].
[labels]
L = Listening
R = Reading
W = Writing
S = Speaking
AUDIO = Audio
QR = Transcript

# The last naming scheme used for each subject (filled in by the program)
[rename_schemes]
"""
