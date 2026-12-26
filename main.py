"""IGCSE Past Papers Downloader

Downloads past papers from dynamicpapers.com (CIE, Edexcel, AQA and OCR),
pastpapers.papacambridge.com (CIE) or papers.xtremepape.rs (CIE and
Edexcel): type a paper code (0580, 9709, 9280, 4MA1, ...) or part of a
subject name (for example "edexcel maths").
"""
import configparser
import os
import re
import time

from pypdf import PdfReader, PdfWriter

import config
import providers
import rename
from providers import papers as paperlib
from providers import web


def mkdir(name):
    """Makes a dir (and parents) if that dir does not exist"""
    os.makedirs(name, exist_ok=True)


def folder_name(paper_code):
    """Turns what the user typed into a safe folder name"""
    return re.sub(r"[^\w.-]+", "_", paper_code.strip()).strip("_") or "papers"

def pdf_merge(folder):
    """Merges all pdfs in a folder (in name order) and returns the writer"""
    pdfs = sorted(f for f in os.listdir(folder)
                 if f.lower().endswith(".pdf")
                 and os.path.isfile(os.path.join(folder, f)))

    merger = PdfWriter()

    for pdf in pdfs:
        merger.append(os.path.join(folder, pdf))

    return merger


def is_blank_page(page):
    """True if the page says BLANK PAGE. If the text can't be read, the page
    is kept (some PDFs have malformed fonts that crash text extraction)."""
    try:
        return "BLANK PAGE" in (page.extract_text() or "")
    except Exception:  # pylint: disable=broad-except
        return False


def remove_blank_pages(input_file_name, output_file_name):
    """Removes all blank pages from a pdf"""
    with open(input_file_name, "rb") as input_file:
        reader = PdfReader(input_file)
        writer = PdfWriter()

        for page in reader.pages:
            if not is_blank_page(page):
                writer.add_page(page)

        with open(output_file_name, "wb") as output_file:
            writer.write(output_file)


def said_yes(answer):
    """True for yes or y"""
    return answer.strip().lower() in ("yes", "y")


def split_codes(text):
    """Codes separated by spaces and/or commas, in lower case"""
    return [code for code in re.split(r"[\s,;]+", text.lower()) if code]


def get_data_from_user():
    """Ask And Get Data About Subject And Dates From User"""
    to_filter = {
        "s": [],
        "m": [],
        "w": [],
    }
    paper_code = input(config.PROMPT_FOR_CODE).strip()
    start_year = int(input("Start Year: "))
    end_year = int(input("End Year: "))

    should_filter = said_yes(input(config.PROMPT_FOR_FILTER))
    if should_filter:
        for season in config.SEASONS:
            answer = input(config.PROMPT_FOR_FILTER_IN_SEASON.format(season))
            if said_yes(answer):
                codes_to_filter = input(config.PROMPT_FOR_PAPER_CODE)
                to_filter[season[0]].extend(split_codes(codes_to_filter))

    return paper_code, start_year, end_year, to_filter


def choose_subjects(matches):
    """Lets the user pick when several subjects match"""
    if len(matches) == 1:
        print("Using: {} ({})".format(matches[0]["label"], matches[0]["url"]))
        return matches
    if len(matches) > 40:
        raise Exception("{} subjects match - be more specific "
                        "(a code or a longer name)".format(len(matches)))

    print("Several subjects match:")
    for number, subject in enumerate(matches, 1):
        print("  [{}] {}".format(number, subject["label"]))
    answer = input("Pick number(s) separated by commas, or 'all': ")
    if answer.strip().lower() == "all":
        return matches

    chosen = []
    for part in answer.split(","):
        part = part.strip()
        if part.isdigit() and 1 <= int(part) <= len(matches):
            chosen.append(matches[int(part) - 1])
    if not chosen:
        raise Exception("No valid selection")
    return chosen


# --------------------------------------------------------------------------
# Download
# --------------------------------------------------------------------------
def filter_papers(papers, to_filter):
    """Drops banned paper types and the codes the user excluded for a season:
    paper numbers (51) or types of file (sf)"""
    output = {}

    for name, paper in papers.items():
        if paper["type"] in config.BANNED_PAPER_TYPES:
            continue
        excluded = to_filter.get(paper["season"], [])
        if paper["variant"].lower() in excluded or paper["type"] in excluded:
            continue
        output[name] = paper

    return output


def warn_unmatched(papers, to_filter):
    """Tells the user about excluded codes that no file has, such as typos"""
    for season in config.SEASONS:
        codes = set()
        for paper in papers.values():
            if paper["season"] == season[0]:
                codes.update((paper["variant"].lower(), paper["type"]))
        unmatched = [c for c in to_filter[season[0]] if c not in codes]
        if unmatched:
            print("Note: no {} files match {}, so excluding that did nothing"
                  .format(season, ", ".join(unmatched)))


def fetch_paper(paper, provider, backups, temp):
    """Downloads a paper into the file temp, from its provider or else from
    the first backup provider that knows where the same file is. Dropped
    connections are retried and resumed (see web.download). Returns None on
    success, or a short description of what went wrong. If the provider's
    file turns out to be of another kind than expected (e.g. .m4a audio),
    paper["ext"] and paper["folder"] are updated to match."""
    problem = None
    try:
        for url, ext in provider.file_candidates(paper):
            problem = web.download(url, temp, ext)
            if problem is None:
                if ext != paper["ext"]:
                    paper["ext"] = ext
                    paper["folder"] = paperlib.folder_for(paper["type"], ext)
                return None
    except Exception as error:  # pylint: disable=broad-except
        problem = web.describe_error(error)
    problem = problem or "no file found"

    for backup in backups:
        url = backup.url_for(paper)
        if not url:
            continue
        try:
            if web.download(url, temp, paper["ext"]) is None:
                print("  ({} failed: {}; got it from {})".format(
                    provider.name, problem, backup.name))
                return None
        except Exception:  # pylint: disable=broad-except
            continue
    return problem


def file_path(base, paper):
    """Where a downloaded paper is saved, e.g.
    <base>/question_papers/2024_0580_s24_qp_12.pdf"""
    safe_name = re.sub(r'[<>:"/\\|?*\s]+', "_", paper["name"])
    return os.path.join(base, paper["folder"], "{}_{}{}".format(
        paper["year"], safe_name, paper["ext"]))


def tidy_folders(base):
    """Moves files that versions before 3.1 saved in question_papers although
    they aren't question papers (inserts, transcripts, grade thresholds, ...)
    into their own folders, so they are neither merged nor downloaded again.
    Only files with standard CIE or Edexcel names are moved."""
    source = os.path.join(base, config.QUESTION_PAPERS_FOLDER)
    if not os.path.isdir(source):
        return

    moved = 0
    for file_name in sorted(os.listdir(source)):
        stem, ext = os.path.splitext(file_name)
        if ext.lower() != ".pdf":
            continue
        kind = paperlib.standard_type(re.sub(r"^\d{4}_", "", stem))
        target = paperlib.folder_for(kind, ".pdf") if kind else None
        if target in (None, config.QUESTION_PAPERS_FOLDER):
            continue

        mkdir(os.path.join(base, target))
        destination = os.path.join(base, target, file_name)
        if os.path.exists(destination):
            os.remove(os.path.join(source, file_name))
        else:
            os.replace(os.path.join(source, file_name), destination)
        moved += 1

    if moved:
        print("Moved {} file(s) that aren't question papers out of {}".format(
            moved, config.QUESTION_PAPERS_FOLDER))


def download_papers(paper_code, papers, provider, backups=()):
    """Downloads all papers (a dict of paper dicts) from a provider, trying
    the backup providers for any paper that fails. Each kind of file goes to
    its own folder: question_papers, mark_scheme, audio, inserts, ..."""
    base = os.path.join(config.DATA_FOLDER, folder_name(paper_code))
    tidy_folders(base)

    # Oldest first. Season letters sort chronologically (j < m < s < r < w).
    ordered = sorted(papers.values(),
                     key=lambda p: (p["year"], p["season"], p["name"]))

    failed = 0
    fetched_any = False
    for paper in ordered:
        name = file_path(base, paper)
        if os.path.exists(name):
            print("Skipping {} (already downloaded)".format(paper["name"]))
            continue

        if fetched_any and config.DELAY_BETWEEN_FILES > 0:
            time.sleep(config.DELAY_BETWEEN_FILES)  # go easy on the site
        fetched_any = True

        print("Downloading {}{}".format(paper["name"], paper["ext"]
                                        if paper["ext"] != ".pdf" else ""))
        mkdir(base)
        temp = os.path.join(base, "{}.part".format(
            os.path.basename(name).rsplit(".", 1)[0]))
        problem = fetch_paper(paper, provider, backups, temp)
        if problem is not None:
            print("  failed ({}), skipping".format(problem))
            if os.path.exists(temp):
                os.remove(temp)
            failed += 1
            continue

        # the provider may have found another kind of file than expected
        name = file_path(base, paper)
        mkdir(os.path.dirname(name))
        if paper["ext"] != ".pdf" or not config.REMOVE_BLANK_PAGES:
            os.replace(temp, name)
            continue

        try:
            remove_blank_pages(temp, name)
            os.remove(temp)
        except Exception as error:  # pylint: disable=broad-except
            # keep the original file rather than losing the download
            print("  could not strip blank pages ({}), keeping as is".format(
                error))
            os.replace(temp, name)

    if failed:
        print("{} file(s) could not be downloaded. Run the program again to "
              "retry them, or pick another website.".format(failed))


def choose_providers():
    """The providers to try, in order: the one the user picks, or all of
    them (in the order from settings.txt) for "auto"."""
    names = list(providers.PROVIDERS)
    print("Websites to download from:")
    for number, name in enumerate(names, 1):
        provider = providers.PROVIDERS[name]
        print("  [{}] {} - {}".format(number, provider.title, provider.boards))
    answer = input(config.PROMPT_FOR_PROVIDER.format(config.PROVIDER))
    answer = answer.strip().lower() or config.PROVIDER

    if answer.isdigit() and 1 <= int(answer) <= len(names):
        answer = names[int(answer) - 1]
    if answer == "auto":
        return [providers.get(name) for name in config.PROVIDER_ORDER]
    return [providers.get(answer)]


def papers_from(provider, paper_code, start_year, end_year):
    """Finds the subject on one provider (letting the user pick) and returns
    its papers"""
    matches = provider.find_subjects(paper_code)
    if not matches:
        raise Exception("no subject matches '{}'".format(paper_code))

    papers, errors = {}, []
    subjects = choose_subjects(matches)
    for subject in subjects:
        try:
            papers.update(provider.get_papers(subject, start_year, end_year))
        except Exception as error:  # pylint: disable=broad-except
            if len(subjects) > 1:
                print("  {}".format(error))
            errors.append(error)

    if not papers:
        raise errors[0] if errors else Exception("no papers found")
    return papers


def download():
    """Downloads past papers"""
    paper_code, start_year, end_year, to_filter = get_data_from_user()
    candidates = choose_providers()

    papers, provider, problems = {}, None, []
    for candidate in candidates:
        if len(candidates) > 1:
            print("Looking on {}...".format(candidate.title))
        try:
            papers = papers_from(candidate, paper_code, start_year, end_year)
        except Exception as error:  # pylint: disable=broad-except
            problems.append("{}: {}".format(candidate.name, error))
            if len(candidates) > 1:
                print("  {}".format(error))
            continue
        provider = candidate
        break

    if provider is None:
        if len(problems) == 1:
            raise Exception(problems[0])
        raise Exception("No website had papers for '{}':\n  {}".format(
            paper_code, "\n  ".join(problems)))

    warn_unmatched(papers, to_filter)
    papers = filter_papers(papers, to_filter)
    print("Found {} files on {}".format(len(papers), provider.name))
    backups = [p for p in providers.PROVIDERS.values() if p is not provider]
    download_papers(paper_code, papers, provider, backups)


def merge():
    """merges past papers"""
    paper_code = input("Enter Paper Code To Merge: ")
    os.chdir(config.DATA_FOLDER)

    os.chdir(folder_name(paper_code))
    tidy_folders(".")
    if not os.path.isdir(config.QUESTION_PAPERS_FOLDER):
        raise Exception("No question papers downloaded for '{}'".format(
            paper_code))
    mkdir(config.MERGED_FOLDER)

    merger = pdf_merge(config.QUESTION_PAPERS_FOLDER)

    os.chdir(config.MERGED_FOLDER)
    with open(config.MERGED_TEMP_FILE, "wb") as file:
        merger.write(file)

    if config.REMOVE_BLANK_PAGES:
        remove_blank_pages(config.MERGED_TEMP_FILE, config.MERGED_FILE)
        os.remove(config.MERGED_TEMP_FILE)
    else:
        os.replace(config.MERGED_TEMP_FILE, config.MERGED_FILE)


def rename_papers():
    """Renames a subject's downloaded files by a scheme the user gives"""
    subject = folder_name(input("Enter Paper Code To Rename: "))
    key = subject.lower()
    labels = dict(config.LABELS, **config.SUBJECT_LABELS.get(key, {}))
    rename.run(os.path.join(config.DATA_FOLDER, subject), subject, labels,
               config.RENAME_SCHEMES.get(key, ""),
               lambda scheme: save_scheme(key, scheme))


def save_scheme(subject, scheme):
    """Remembers a subject's naming scheme in settings.txt, keeping the rest
    of the file as it is"""
    try:
        with open(config.SETTINGS_FILE, encoding="utf-8-sig") as file:
            lines = file.read().splitlines()
        new_line = "{} = {}".format(subject, scheme)
        names = [line.strip().lower() for line in lines]
        if "[rename_schemes]" not in names:
            lines += ["", "[rename_schemes]", new_line]
        else:
            start = names.index("[rename_schemes]") + 1
            end = next((i for i in range(start, len(lines))
                        if names[i].startswith("[")), len(lines))
            for i in range(start, end):
                if re.split(r"[=:]", names[i])[0].strip() == subject:
                    lines[i] = new_line
                    break
            else:
                lines.insert(start, new_line)
        temp = config.SETTINGS_FILE + ".tmp"
        with open(temp, "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")
        os.replace(temp, config.SETTINGS_FILE)
    except OSError as error:
        print("Could not save the scheme in settings.txt ({})".format(error))


def load_labels(parser):
    """Applies the [labels], [labels <subject>] and [rename_schemes] sections
    of settings.txt"""
    for name in parser.sections():
        if name.split()[:1] != ["labels"]:
            continue
        labels = {}
        for code, word in parser[name].items():
            problem = ("The word is missing" if not word
                       else rename.text_problem(word))
            if problem:
                raise ValueError("settings.txt, [{}], line '{} = {}': {}"
                                 .format(name, code.upper(), word, problem))
            labels[code.upper()] = word
        subject = folder_name(name[len("labels"):]).lower()
        if name.strip() == "labels":
            config.LABELS = dict(config.LABELS, **labels)
        else:
            config.SUBJECT_LABELS[subject] = labels
    if parser.has_section("rename_schemes"):
        config.RENAME_SCHEMES = dict(parser["rename_schemes"])


def load_settings():
    """Applies settings.txt (next to the program) on top of the defaults in
    config.py. Creates the file with defaults if it does not exist yet."""
    path = config.SETTINGS_FILE
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as file:
            file.write(config.SETTINGS_TEMPLATE)
        print("Created {}".format(path))
        return

    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(path, encoding="utf-8-sig")  # Notepad may add a BOM
    except configparser.Error:
        raise ValueError("settings.txt is not formatted correctly - it must "
                         "start with a [settings] line and use name = value "
                         "lines") from None
    if not parser.has_section("settings"):
        raise ValueError("settings.txt needs a [settings] line at the top")
    section = parser["settings"]
    load_labels(parser)

    password = section.get("password", "").strip()
    if password and not config.SITE_PASSWORD:      # env var wins
        config.SITE_PASSWORD = password

    folder = section.get("downloads_folder", "").strip()
    if folder:
        config.DATA_FOLDER = (folder if os.path.isabs(folder)
                              else os.path.join(config.BASE_DIR, folder))

    skip_types = section.get("skip_types")
    if skip_types is not None:
        config.BANNED_PAPER_TYPES = split_codes(skip_types)

    provider = section.get("provider", "").strip().lower()
    if provider:
        if provider != "auto":
            providers.get(provider)  # complains about unknown names
        config.PROVIDER = provider

    order = section.get("provider_order", "").lower().split()
    if order:
        for name in order:
            providers.get(name)
        # sites left out of the list are still tried, last
        config.PROVIDER_ORDER = order + [name for name in providers.PROVIDERS
                                         if name not in order]

    try:
        config.REMOVE_BLANK_PAGES = section.getboolean(
            "remove_blank_pages", fallback=config.REMOVE_BLANK_PAGES)
        config.AUTO_PASSWORD = section.getboolean(
            "auto_password", fallback=config.AUTO_PASSWORD)
        config.TIMEOUT = int(section.get("timeout", config.TIMEOUT))
        config.DOWNLOAD_ATTEMPTS = max(1, int(section.get(
            "download_attempts", config.DOWNLOAD_ATTEMPTS)))
        config.DELAY_BETWEEN_FILES = max(0.0, float(section.get(
            "delay_between_files", config.DELAY_BETWEEN_FILES)))
    except ValueError:
        raise ValueError("remove_blank_pages and auto_password must be yes "
                         "or no, and timeout, download_attempts and "
                         "delay_between_files must be numbers") from None

def main():
    """Main Loop"""
    print("IGCSE Past Paper Downloader v{}\n".format(config.VERSION))
    load_settings()
    operation = input(config.PROMPT_OPERATION).strip().lower()
    if operation == "merge":
        merge()
    elif operation == "rename":
        rename_papers()
    else:
        download()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # pylint: disable=broad-except
        print("Error: {}".format(error))
    input("\nPress Enter to exit...")