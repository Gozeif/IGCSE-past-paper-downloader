"""Bulk renaming of a subject's downloaded files.

The user gives a naming scheme such as {code}_{type}_{skill}_{month}{yy}. The
parts are read from each file's name (and the folder it is in), the new names
are previewed, and every rename is logged so that it can be undone.
"""
import difflib
import json
import os
import re

import config
from providers import papers as paperlib

# The parts of a scheme, in the order they are listed to the user
PARTS = ("code", "type", "paper", "skill", "month", "mm", "yy", "year",
         "original")
LOG_FILE = "rename_log.json"

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep",
          "Oct", "Nov", "Dec")
# CIE names only give the exam season
CIE_MONTHS = {"m": 3, "s": 6, "w": 11}
# What the files of a folder are, when their own name doesn't say. Folders
# that hold several kinds of files are left out.
FOLDER_TYPES = {
    config.QUESTION_PAPERS_FOLDER: "QP",
    config.MARK_SCHEME_FOLDER: "MS",
    "inserts": "IN",
    "transcripts": "QR",
    "examiner_reports": "ER",
    "grade_thresholds": "GT",
}
SKILL_WORDS = {"listening": "L", "reading": "R", "writing": "W",
               "speaking": "S"}

PART_RE = re.compile(r"\{([^{}]*)\}")
FORBIDDEN_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
YEAR_PREFIX_RE = re.compile(r"((?:19|20)\d{2})_(.+)")
MONTH_YEAR_RE = re.compile(
    paperlib.MONTH_RE + r"[\s_-]?((?:19|20)\d{2}|\d{2})(?!\d)", re.IGNORECASE)
YEAR_MONTH_NAME_RE = re.compile(
    r"(?<!\d)((?:19|20)\d{2})[\s_-]?" + paperlib.MONTH_RE, re.IGNORECASE)
# Syllabus codes of AQA (8300) and OCR (J560), when the folder isn't a code
OTHER_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])([JH]\d{3}|[5-9]\d{3})(?=\d?[A-Z]{0,2}(?:[-_]|$))")
# Paper numbers: 1, 01, 1H, PH05
PAPER_NUMBER = r"(0?\d[A-Z]{0,2}|[A-Z]{2}\d{2})(?![A-Za-z0-9])"


# --------------------------------------------------------------------------
# Reading the parts from a name
# --------------------------------------------------------------------------
def _find_date(stem):
    """(month number, year) of a name, None for what it doesn't say"""
    def number(name):
        return MONTHS.index(name[:3].title()) + 1

    match = MONTH_YEAR_RE.search(stem)              # 7Nov19, June-2019
    if match:
        year = match.group(2)
        return number(match.group(1)), (
            int(year) if len(year) == 4 else paperlib.year_from_yy(year))
    match = YEAR_MONTH_NAME_RE.search(stem)         # 2020_November
    if match:
        return number(match.group(2)), int(match.group(1))
    match = paperlib.YEAR_MONTH_RE.search(stem)     # 2024-06
    if match:
        return int(match.group(2)), int(match.group(1))
    match = paperlib.YEAR_RE.search(stem)
    return None, int(match.group()) if match else None


def _find_type(stem, folder):
    """Type code of a file without a standard name: one written in capitals
    in its name if that fits its folder, else what the folder holds"""
    for token in re.split(r"[-_\s]+", stem):
        if (token.isupper()
                and config.TYPE_FOLDERS.get(token.lower()) == folder):
            return token
    return FOLDER_TYPES.get(folder)


def _find_skill(stem, code, letters):
    """Letter of the skill a paper tests, from a word (listening) or from a
    letter right after the code or "Paper" (9280-L, Paper-S)"""
    found = {letter for word, letter in SKILL_WORDS.items()
             if re.search(r"(?<![a-z])" + word + r"(?![a-z])", stem.lower())}
    if len(found) == 1:
        return found.pop()
    if letters:
        match = re.search(
            r"(?:{}|(?<![A-Za-z])[Pp]aper)[-_\s]([{}])(?![A-Za-z0-9])".format(
                re.escape(code or "Paper"), "".join(sorted(letters))), stem)
        if match:
            return match.group(1)
    return None


def _find_paper(stem, code):
    """Paper number, e.g. 1H in AQA-83001H-QP-JUN19 or paper-1h-jun19"""
    match = re.search(r"(?<![a-z])(?:paper|unit|component)[-_\s]?"
                      + PAPER_NUMBER, stem, re.IGNORECASE)
    if match is None and code:
        match = re.search(r"(?<![A-Za-z0-9])" + re.escape(code) + r"[-_]?"
                          + PAPER_NUMBER, stem)
    return match.group(1).upper() if match else None


def read_parts(file_name, folder, subject, labels):
    """{part: text, or None if the file doesn't have it} for a file called
    file_name in folder (question_papers, ...) of a subject's downloads"""
    original, ext = os.path.splitext(file_name)
    code = None
    if re.fullmatch(r"(?=.*\d)[A-Za-z0-9]{3,6}", subject):
        code = subject.upper()

    # The downloader puts the year in front of the website's name
    stem, year = original, None
    match = YEAR_PREFIX_RE.fullmatch(original)
    if match and (match.group(1) != code or code in match.group(2)):
        year, stem = int(match.group(1)), match.group(2)

    paper = skill = month = None
    cie = paperlib.CIE_RE.fullmatch(stem)
    edexcel = None if cie else paperlib.EDEXCEL_RE.match(stem)
    if edexcel and not 1 <= int(edexcel["date"][4:6]) <= 12:
        edexcel = None

    if cie:
        code = cie["code"]
        kind = cie["type"].upper()
        paper = cie["variant"]
        month = CIE_MONTHS.get(cie["season"].lower())
        year = paperlib.year_from_yy(cie["yy"])
    elif edexcel:
        code = edexcel["code"].upper()
        kind = edexcel["type"].lower()
        kind = paperlib.EDEXCEL_TYPES.get(kind, kind).upper()
        paper = edexcel["paper"].upper()
        year, month = int(edexcel["date"][:4]), int(edexcel["date"][4:6])
    else:
        if code is None:
            match = OTHER_CODE_RE.search(stem)
            code = match.group(1) if match else None
        kind = _find_type(stem, folder)
        skill = _find_skill(stem, code, {k for k in labels if len(k) == 1})
        paper = _find_paper(stem, code)
        month, name_year = _find_date(stem)
        year = name_year or year

    if paperlib.is_audio(ext.lower()):
        kind = "AUDIO"
    return {
        "code": code,
        "type": labels.get(kind, kind),
        "paper": paper,
        "skill": labels.get(skill, skill),
        "month": MONTHS[month - 1] if month else None,
        "mm": "{:02d}".format(month) if month else None,
        "yy": "{:02d}".format(year % 100) if year else None,
        "year": str(year) if year else None,
        "original": original.replace(".", "_"),
    }


# --------------------------------------------------------------------------
# Schemes
# --------------------------------------------------------------------------
def text_problem(text):
    """Why text can't be part of a file name, or None if it can"""
    if "." in text:
        return "Names can't contain periods. Try _ or - instead."
    match = FORBIDDEN_RE.search(text)
    if match:
        return "Names can't contain {}".format(
            match.group() if match.group().isprintable()
            else "control characters")
    return None


def parts_of(scheme):
    """Names of the parts a scheme uses"""
    return [part.strip().lower() for part in PART_RE.findall(scheme)]


def scheme_problem(scheme, subject, applicable):
    """What is wrong with a scheme, or None if it can be used"""
    problem = text_problem(scheme)
    if problem:
        return problem
    if re.search(r"[{}]", PART_RE.sub("", scheme)):
        return "Each part needs a { before it and a } after it, like {code}"

    parts = parts_of(scheme)
    for part in parts:
        if part not in PARTS:
            close = difflib.get_close_matches(part, PARTS, 1)
            return "Unknown part {{{}}}.{}".format(
                part, " Did you mean {{{}}}?".format(close[0]) if close
                else " Pick from the list above.")
        if part not in applicable:
            return "{{{}}} isn't applicable to {}".format(part, subject)
    if not parts:
        return ("Use at least one part, like {code}, or every file would get "
                "the same name")
    return None


def apply_scheme(scheme, values):
    """The name (without extension) a scheme gives"""
    return PART_RE.sub(lambda m: values[m.group(1).strip().lower()],
                       scheme).strip()


# --------------------------------------------------------------------------
# Files and the log
# --------------------------------------------------------------------------
class Log:
    """Which files were renamed, as {folder: {current name: original name}}.
    Written after every change, so that an interrupted batch can be undone."""

    def __init__(self, base):
        self.base = base
        self.path = os.path.join(base, LOG_FILE)
        self.names = {}
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as file:
                saved = json.load(file)
            # forget files that were deleted or renamed by hand
            self.names = {
                folder: {str(name): str(original)
                         for name, original in names.items()
                         if os.path.isfile(os.path.join(base, folder, name))}
                for folder, names in saved.items()}
        except (ValueError, AttributeError):
            raise ValueError("{} is damaged. Delete it to carry on (earlier "
                             "renames can't be undone then)".format(
                                 self.path)) from None

    def original(self, folder, name):
        """The name a file was downloaded with"""
        return self.names.get(folder, {}).get(name, name)

    def entries(self):
        """All renamed files, as sorted (folder, current, original)"""
        return sorted((folder, name, original)
                      for folder, names in self.names.items()
                      for name, original in names.items())

    def move(self, folder, name, new_name, original):
        """Renames a file and logs it. The new entry is saved first, so a
        renamed file is never missing from the log."""
        names = self.names.setdefault(folder, {})
        before = dict(names)
        if new_name != original:
            names[new_name] = original
            self.save()
        try:
            os.replace(os.path.join(self.base, folder, name),
                       os.path.join(self.base, folder, new_name))
        except OSError:
            self.names[folder] = before
            self.save()
            raise
        if name != new_name:
            names.pop(name, None)
        self.save()

    def forget(self, folder, name):
        """Drops a file that no longer exists"""
        self.names.get(folder, {}).pop(name, None)
        self.save()

    def save(self):
        """Writes the log, or removes it when nothing is renamed"""
        names = {folder: entry for folder, entry in self.names.items()
                 if entry}
        if not names:
            if os.path.exists(self.path):
                os.remove(self.path)
            return
        temp = self.path + ".tmp"
        with open(temp, "w", encoding="utf-8") as file:
            json.dump(names, file, indent=2, ensure_ascii=False)
        os.replace(temp, self.path)


def list_files(base):
    """(folder, file name) of every paper and audio file of a subject,
    question papers first"""
    folders = sorted(
        (f for f in os.listdir(base) if f != config.MERGED_FOLDER
         and os.path.isdir(os.path.join(base, f))),
        key=lambda f: (f != config.QUESTION_PAPERS_FOLDER,
                       f != config.MARK_SCHEME_FOLDER, f))
    return [(folder, name) for folder in folders
            for name in sorted(os.listdir(os.path.join(base, folder)))
            if os.path.splitext(name)[1].lower()
            in (".pdf",) + tuple(config.AUDIO_EXTENSIONS)
            and os.path.isfile(os.path.join(base, folder, name))]


def read_files(base, subject, labels, log):
    """The files of a subject with their parts. Files renamed before are read
    from their original name, so no information is lost by renaming."""
    files = []
    for folder, name in list_files(base):
        original = log.original(folder, name)
        files.append({"folder": folder, "name": name, "original": original,
                      "values": read_parts(original, folder, subject,
                                           labels)})
    return files


def make_plan(files, scheme):
    """Works out what a scheme does, without touching any file. Returns
    (moves, skipped, unchanged): moves are {folder, name, new, original,
    replaces}, where replaces lists earlier copies of the same download;
    skipped are (file, reason); unchanged is a number."""
    moves, skipped, unchanged = [], [], 0
    parts = parts_of(scheme)

    # A file downloaded again stands in for its earlier, renamed copies
    fresh = {(f["folder"], f["original"]) for f in files
             if f["name"] == f["original"]}
    older = {}
    for file in files:
        key = (file["folder"], file["original"])
        if file["name"] != file["original"] and key in fresh:
            older.setdefault(key, []).append(file["name"])

    wanted = {}
    for file in files:
        key = (file["folder"], file["original"])
        if file["name"] in older.get(key, ()):
            continue
        missing = [p for p in parts if not file["values"][p]]
        if missing:
            skipped.append((file, "no {} found".format(" or ".join(
                "{" + p + "}" for p in missing))))
            continue
        ext = os.path.splitext(file["name"])[1]
        new = apply_scheme(scheme, file["values"]) + ext
        wanted.setdefault((file["folder"], new.casefold()), []).append(
            (file, new, older.get(key, [])))

    on_disk = {(f["folder"], f["name"].casefold()) for f in files}
    for (folder, key), group in wanted.items():
        if len(group) > 1:
            skipped.extend((file, "{} files would be called {}".format(
                len(group), os.path.splitext(new)[0]))
                           for file, new, _ in group)
            continue
        file, new, replaces = group[0]
        if new == file["name"] and not replaces:
            unchanged += 1
        elif ((folder, key) in on_disk
              and key != file["name"].casefold()
              and key not in [name.casefold() for name in replaces]):
            skipped.append((file, "another file is already called {}".format(
                os.path.splitext(new)[0])))
        else:
            moves.append({"folder": folder, "name": file["name"], "new": new,
                          "original": file["original"],
                          "replaces": replaces})
    return moves, skipped, unchanged


def carry_out(base, moves, log):
    """Renames the files of a plan. Returns how many were renamed."""
    done = 0
    for move in moves:
        folder, new = move["folder"], move["new"]
        path = os.path.join(base, folder, new)
        try:
            taken = [move["name"]] + move["replaces"]
            if (os.path.exists(path) and new.casefold()
                    not in [name.casefold() for name in taken]):
                raise FileExistsError(17, "a file with the new name exists")
            log.move(folder, move["name"], new, move["original"])
            done += 1
            for name in move["replaces"]:
                if name.casefold() != new.casefold():
                    os.remove(os.path.join(base, folder, name))
                    log.forget(folder, name)
        except OSError as error:
            print("  could not rename {} ({})".format(
                os.path.splitext(move["name"])[0],
                error.strerror or error))
    return done


# --------------------------------------------------------------------------
# Talking to the user
# --------------------------------------------------------------------------
def suggestions(files):
    """Ready-made schemes, using the parts that most of the files have"""
    common = {part for part in PARTS
              if 2 * sum(bool(f["values"][part]) for f in files)
              >= len(files)}
    which = [p for p in ("paper", "skill") if p in common]
    ids = "_".join("{" + p + "}" for p in which)
    words = " ".join("Paper {paper}" if p == "paper" else "{skill}"
                     for p in which)
    schemes = [
        "_".join(filter(None, ["{code}_{type}", ids, "{month}{yy}"])),
        "_".join(filter(None, ["{year}-{mm}_{code}", ids, "{type}"])),
        " ".join(filter(None, [words, "{type} {month} {year}"])),
    ]
    return [s for s in schemes if common.issuperset(parts_of(s))]


def example_for(scheme, files):
    """The name a scheme gives for the first file that has all its parts"""
    for file in files:
        if all(file["values"][p] for p in parts_of(scheme)):
            return apply_scheme(scheme, file["values"])
    return None


def ask_own_scheme(subject, files, example, applicable):
    """Lets the user write a scheme, until there is one they like"""
    print("\nParts you can use, with their values for this file:")
    for part in PARTS:
        value = example["values"][part]
        if not value:
            value = ("(not in this file)" if part in applicable
                     else "not applicable")
        print("  {:<12}{}".format("{" + part + "}", value))
    print()

    answer = input("Your scheme: ").strip()
    while True:
        problem = scheme_problem(answer, subject, applicable)
        gives = None if problem else example_for(answer, [example] + files)
        if problem is None and gives is None:
            problem = "No file has all of these parts"
        if problem:
            print(problem)
            answer = input("Your scheme: ").strip()
            continue
        print("This gives:  {}".format(gives))
        reply = input("Use this scheme? (yes, or type another): ").strip()
        if reply.lower() in ("yes", "y"):
            return answer
        if reply.lower() in ("", "no", "n"):
            reply = input("Your scheme: ").strip()
        answer = reply


def choose_scheme(subject, files, last):
    """Lets the user pick a scheme or write one"""
    applicable = {part for part in PARTS
                  if any(f["values"][part] for f in files)}
    example = max(files, key=lambda f: sum(map(bool, f["values"].values())))
    print("\nExample file: {}\n".format(
        os.path.splitext(example["original"])[0]))

    schemes = suggestions(files)
    if last:
        problem = scheme_problem(last, subject, applicable)
        if problem:
            print("The saved scheme {} can't be used: {}".format(
                last, problem))
            last = ""
        else:
            schemes = [last] + [s for s in schemes if s != last]
    schemes = [s for s in schemes if example_for(s, [example] + files)]

    print("Choose a naming scheme:")
    for number, scheme in enumerate(schemes, 1):
        print("  [{}] {}{}".format(
            number, example_for(scheme, [example] + files),
            "   (last used)" if scheme == last else ""))
    own = len(schemes) + 1
    print("  [{}] Write your own".format(own))
    while True:
        answer = input("Scheme (number, or Enter for 1): ").strip() or "1"
        if answer.isdecimal() and 1 <= int(answer) <= own:
            break
        print("Type a number from 1 to {}".format(own))
    if int(answer) == own:
        return ask_own_scheme(subject, files, example, applicable)
    return schemes[int(answer) - 1]


def show_moves(moves):
    """Prints old and new names by folder (without extensions)"""
    folder = None
    for move in moves:
        if move["folder"] != folder:
            folder = move["folder"]
            print("\n{}/".format(folder))
        print("  {}\n    -> {}{}".format(
            os.path.splitext(move["name"])[0],
            os.path.splitext(move["new"])[0],
            "   (replaces the earlier copy)" if move.get("replaces")
            else ""))


def show_skipped(skipped):
    """Prints the files that keep their name, and why"""
    if skipped:
        print("\nLeft alone:")
        for file, reason in skipped:
            print("  {}/{}   ({})".format(
                file["folder"], os.path.splitext(file["name"])[0], reason))


def confirmed(question):
    """True if the user answers yes"""
    return input("\n" + question).strip().lower() in ("yes", "y")


def undo(base, log):
    """Gives renamed files back the names they were downloaded with"""
    moves, skipped = [], []
    for folder, name, original in log.entries():
        if (os.path.exists(os.path.join(base, folder, original))
                and original.casefold() != name.casefold()):
            skipped.append(({"folder": folder, "name": name},
                            "a file with its old name exists"))
        else:
            moves.append({"folder": folder, "name": name, "new": original,
                          "original": original, "replaces": []})
    show_moves(moves)
    show_skipped(skipped)
    if not moves:
        print("\nNothing to undo")
    elif confirmed("Give {} file(s) their old names back? (yes or no): "
                   .format(len(moves))):
        print("Restored {} file(s)".format(carry_out(base, moves, log)))
    else:
        print("Nothing was changed")


def run(base, subject, labels, last_scheme, save_scheme):
    """The rename operation for the subject downloaded in the folder base.
    save_scheme(scheme) remembers the scheme for next time."""
    if not os.path.isdir(base):
        raise Exception("Nothing downloaded for '{}'".format(subject))
    log = Log(base)
    if log.entries():
        answer = input("{} file(s) were renamed before. Rename again or undo "
                       "(rename or undo): ".format(len(log.entries())))
        if answer.strip().lower() == "undo":
            undo(base, log)
            return

    files = read_files(base, subject, labels, log)
    if not files:
        raise Exception("Nothing downloaded for '{}'".format(subject))

    scheme = choose_scheme(subject, files, last_scheme)
    moves, skipped, unchanged = make_plan(files, scheme)
    show_moves(moves)
    show_skipped(skipped)
    if unchanged:
        print("\n{} file(s) already have the right name".format(unchanged))
    if not moves:
        print("\nNothing to rename")
        return
    if not confirmed("Rename {} file(s)? (yes or no): ".format(len(moves))):
        print("Nothing was changed")
        return
    done = carry_out(base, moves, log)
    save_scheme(scheme)
    print("Renamed {} file(s). To go back, run rename again and choose undo."
          .format(done))
