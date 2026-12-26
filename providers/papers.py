"""Working out what a paper is (year, season, type, variant) from its file
name and the text around its link. Shared by all providers."""
import os
import re
from urllib.parse import unquote, urljoin, urlparse

import config

# CIE:     0580_s19_qp_12.pdf
# Edexcel: 4MA1_1H_que_20190515.pdf or 4bi1-1b-que-20240511.pdf
CIE_RE = re.compile(
    r"(?P<code>\d{4})_(?P<season>[smwy])(?P<yy>\d{2})_(?P<type>[a-z]{2})"
    r"(?:_(?P<variant>[\w-]+))?", re.IGNORECASE)
EDEXCEL_RE = re.compile(
    r"(?P<code>[A-Z0-9]{4,5})[_-](?P<paper>[0-9A-Z]+)[_-](?P<type>[a-z]+)[_-]"
    r"(?P<date>\d{8})", re.IGNORECASE)
EDEXCEL_TYPES = {"que": "qp", "rms": "ms", "msc": "ms", "ins": "in"}

YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
# 2024-06 in names such as 2024-unit1-2024-06-PH01-qp
YEAR_MONTH_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_](0[1-9]|1[0-2])(?!\d)")
# Words that give away the type of a file with no standard name (AQA, OCR,
# ...), looked for in its name and the text around its link
OTHER_TYPES = {
    "in": r"inserts?|(?:resource|source) booklets?",
    "qr": r"(?:tape)?transcripts?|tapescripts?",
    "er": r"examiner'?s? (?:reports?|feedback)|principal examiner",
    "gt": r"grade (?:thresholds?|boundar(?:y|ies))",
    "stats": r"results? (?:snapshots?|statistics)",   # -> the other folder
}
# Parts of a file name that give its type, e.g. AQA-9630-Unit-5-PH05-IN-JUN26.
# Matched in capitals only, so the word "in" in a title doesn't count.
NAME_TOKEN_TYPES = {"IN": "in", "INS": "in"}
MONTH_RE = (r"(?<![a-z])(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
            r"june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
            r"nov(?:ember)?|dec(?:ember)?)(?![a-z])")
MONTH_SEASON = {"jan": "j", "feb": "j", "mar": "m", "apr": "m", "may": "s",
                "jun": "s", "jul": "s", "aug": "r", "sep": "w", "oct": "w",
                "nov": "w", "dec": "w"}
NUMBER_SEASON = {1: "j", 2: "j", 3: "m", 4: "m", 5: "s", 6: "s", 7: "s",
                 8: "r", 9: "w", 10: "w", 11: "w", 12: "w"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "summary"}


def year_from_yy(yy):
    """Two digit year to four digits"""
    yy = int(yy)
    return 2000 + yy if yy < 70 else 1900 + yy


def extension_of(url):
    """".pdf" or an audio extension such as ".mp3" for a downloadable file,
    else "" """
    path = unquote(urlparse(url).path).rstrip("/")
    ext = os.path.splitext(path)[1].lower()
    return ext if ext == ".pdf" or ext in config.AUDIO_EXTENSIONS else ""


def is_audio(ext):
    """True for an audio file extension"""
    return ext in config.AUDIO_EXTENSIONS


def folder_for(paper_type, ext):
    """The download folder of a file: audio in its own folder, everything
    else by type (question papers, mark schemes, inserts, ...)"""
    if is_audio(ext):
        return config.AUDIO_FOLDER
    return config.TYPE_FOLDERS.get(paper_type, config.OTHER_FOLDER)


def make_paper(stem, url, year, season, paper_type, variant, ext=None):
    """A paper as the rest of the program uses it. ext is taken from the
    url unless given (".pdf" if the url doesn't say)."""
    ext = ext or extension_of(url) or ".pdf"
    if is_audio(ext):
        paper_type = "sf"   # also for boards that don't use CIE's codes
    return {
        "name": stem,
        "url": url,
        "ext": ext,
        "year": year,
        "season": season,
        "type": paper_type,
        "variant": variant,
        "folder": folder_for(paper_type, ext),
    }


def standard_type(stem):
    """Type of a file with a CIE or Edexcel name, or None for other names"""
    match = CIE_RE.fullmatch(stem)
    if match:
        return match["type"].lower()
    match = EDEXCEL_RE.match(stem)
    if match:
        kind = match["type"].lower()
        return EDEXCEL_TYPES.get(kind, kind)
    return None


def stem_of(url):
    """File name of a url without its extension (or the last part of the
    path for urls that end in a slash)"""
    path = unquote(urlparse(url).path).rstrip("/")
    return os.path.splitext(os.path.basename(path))[0]


def _context_year(link):
    """Year from the closest heading above a link (for pages that group
    papers under year headings)"""
    heading = link.find_previous(
        lambda tag: tag.name in HEADING_TAGS and YEAR_RE.search(
            tag.get_text()))
    if heading is None:
        return None
    year_match = YEAR_RE.search(heading.get_text())
    return int(year_match.group()) if year_match else None


def _table_context(link):
    """For a link in a table cell: the text of the row's first cell (e.g.
    "June 2024") and of the column's header (e.g. "Mark Scheme")"""
    cell = link.find_parent(["td", "th"])
    row = cell.find_parent("tr") if cell is not None else None
    if row is None:
        return ""

    cells = row.find_all(["td", "th"], recursive=False)
    parts = []
    if cells and cells[0] is not cell:
        parts.append(cells[0].get_text(" ", strip=True))

    table = row.find_parent("table")
    header = table.find("tr") if table is not None else None
    if header is not None and header is not row and cell in cells:
        headers = header.find_all(["td", "th"], recursive=False)
        column = cells.index(cell)
        if column < len(headers):
            parts.append(headers[column].get_text(" ", strip=True))
    return " ".join(parts)


def parse_paper(url, text, link=None, stem=None):
    """Works out year/season/type of a pdf link, or None if there is no year.
    Understands CIE and Edexcel file names, else guesses from name and text."""
    stem = stem or stem_of(url)

    match = CIE_RE.fullmatch(stem)
    if match:
        return make_paper(stem, url, year_from_yy(match["yy"]),
                          match["season"].lower(), match["type"].lower(),
                          match["variant"] or "")

    match = EDEXCEL_RE.match(stem)
    if match:
        year, month = int(match["date"][:4]), int(match["date"][4:6])
        if 1990 <= year <= 2100 and 1 <= month <= 12:
            kind = match["type"].lower()
            return make_paper(stem, url, year, NUMBER_SEASON[month],
                              EDEXCEL_TYPES.get(kind, kind), match["paper"])

    # Unknown naming (e.g. AQA): guess from the file name, the link text and,
    # for links in a table, the row's session and the column's heading
    in_table = False
    if link is not None:
        context = _table_context(link)
        in_table = bool(context)
        text = "{} {}".format(text, context)
    haystack = "{} {}".format(stem, text).lower()
    month = re.search(MONTH_RE, haystack)
    year_month = YEAR_MONTH_RE.search(haystack)

    year = None
    found = YEAR_RE.search(haystack)
    if year_month:
        year = int(year_month.group(1))
    elif found:
        year = int(found.group())
    elif month:
        short = re.search(MONTH_RE + r"[\s_-]?(\d{2})(?!\d)", haystack)
        if short:
            year = year_from_yy(short.group(2))
    if year is None and link is not None and not in_table:
        year = _context_year(link)  # (a table row gives its own session)
    if year is None:
        return None

    if month:
        season = MONTH_SEASON[month.group(1)[:3]]
    elif year_month:
        season = NUMBER_SEASON[int(year_month.group(2))]
    else:
        season = "x"

    paper_type = "ms" if re.search(
        r"(?<![a-z])(ms|rms|msc|mark ?scheme|markscheme|marking)(?![a-z])",
        haystack) else "qp"
    for kind, words in OTHER_TYPES.items():
        if re.search(r"(?<![a-z])(?:" + words + r")(?![a-z])", haystack):
            paper_type = kind
    for token in re.split(r"[-_\s.]+", stem):
        if token in NAME_TOKEN_TYPES:
            paper_type = NAME_TOKEN_TYPES[token]
    for banned in config.BANNED_PAPER_TYPES:
        if re.search(r"(?<![a-z])" + banned + r"(?![a-z])", haystack):
            paper_type = banned
            break

    return make_paper(stem, url, year, season, paper_type, "")


def file_link(base_url, href):
    """The default link test: a link to a pdf or an audio file"""
    url = urljoin(base_url, href)
    return url if extension_of(url) else None


def collect_papers(soup, base_url, start_year, end_year, link_url=file_link):
    """Returns {name: paper} for every paper linked on a page whose year is in
    range. link_url(base_url, href) gives the paper url of a link, or None
    if the link is not a paper."""
    found, unknown = {}, []
    for link in soup.find_all("a", href=True):
        url = link_url(base_url, link["href"])
        if url is None:
            continue

        paper = parse_paper(url, link.get_text(" ", strip=True), link)
        if paper is None:
            unknown.append(url)
        elif start_year <= paper["year"] <= end_year:
            found[paper["name"]] = paper

    if unknown:
        print("  note: {} paper link(s) had no recognizable year, e.g. {}"
              .format(len(unknown), unknown[0]))
    return found


def edexcel_names(query, subjects):
    """Edexcel International GCSE subjects named in config.EDEXCEL_CODES for
    a code such as 4MA1 (Edexcel subject names carry no codes)"""
    names = config.EDEXCEL_CODES.get(query.strip().upper())
    if not names:
        return []
    return [s for s in subjects
            if s["board"].startswith("Edexcel")
            and re.search(r"igcse|international[ +_-]gcse",
                          s["url"] + " " + s["label"], re.IGNORECASE)
            and s["name"].lower() in names]


def find_in_subjects(query, subjects):
    """Subjects whose name contains the code as a whole word; else (Edexcel
    codes) subjects with a mapped name; else subjects whose label has all
    the words of the query"""
    query = query.strip()
    if not query:
        return []

    pattern = re.compile(
        r"(?<![A-Za-z0-9])" + re.escape(query) + r"(?![A-Za-z0-9])",
        re.IGNORECASE)
    matches = [s for s in subjects if pattern.search(s["name"])]
    if matches:
        return matches

    matches = edexcel_names(query, subjects)
    if matches:
        return matches

    words = query.lower().split()
    return [s for s in subjects
            if all(word in s["label"].lower() for word in words)]
