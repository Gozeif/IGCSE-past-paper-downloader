"""papers.xtremepape.rs: CIE (IGCSE, O Level, AS & A Level) and Edexcel
(International GCSE, Advanced Level).

The site is a plain folder listing. CIE subjects hold their files
directly; Edexcel subjects have a folder per session ("2024 Jun"), which
may be split again into Question-paper, Mark-scheme, ... folders."""
import re
from urllib.parse import parse_qs, quote, urljoin, urlparse

from . import papers as paperlib
from . import web
from .base import Provider

SITE_URL = "https://papers.xtremepape.rs/"
LIST_URL = SITE_URL + "index.php?dirpath=./{}&order=0"
SECTIONS = {
    "CIE": ["CAIE/IGCSE/", "CAIE/O Level/", "CAIE/AS and A Level/"],
    "Edexcel": ["Edexcel/International GCSE/", "Edexcel/Advanced Level/"],
}
# "2024 Jun", "2019 Oct-Nov", ... (a session folder of an Edexcel subject)
SESSION_RE = re.compile(r"^(?P<year>(?:19|20)\d{2})\b(?P<rest>.*)$")
MAX_DEPTH = 3


def list_url(folder):
    """The listing page of a folder such as CAIE/IGCSE/"""
    return LIST_URL.format(quote(folder, safe="/()"))


def read_listing(folder):
    """(sub-folders, files) of a folder: names of sub-folders and the urls
    of pdf files"""
    soup = web.get_soup(list_url(folder))
    folders, files = [], []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        query = parse_qs(urlparse(href).query)
        if "dirpath" in query:
            path = query["dirpath"][0]
            path = path[2:] if path.startswith("./") else path
            if path.startswith(folder) and path != folder:
                name = path[len(folder):].strip("/")
                if name and "/" not in name and name not in folders:
                    folders.append(name)
        else:
            url = urljoin(SITE_URL, href)
            if (urlparse(url).netloc == urlparse(SITE_URL).netloc
                    and urlparse(url).path.lower().endswith(".pdf")
                    and url not in files):
                files.append(url)
    return folders, files


def folder_session(name):
    """(year, season letter) of a session folder name, or None"""
    match = SESSION_RE.match(name.strip())
    if match is None:
        return None
    month = re.search(paperlib.MONTH_RE, match["rest"].lower())
    season = paperlib.MONTH_SEASON[month.group(1)[:3]] if month else None
    return int(match["year"]), season


class XtremePapers(Provider):
    name = "xtremepapers"
    title = "XtremePapers (papers.xtremepape.rs)"
    boards = "CIE, Edexcel"

    def __init__(self):
        self._subjects = None

    def all_subjects(self):
        """Every subject folder (read once)"""
        if self._subjects is not None:
            return self._subjects

        subjects = []
        for board, folders in SECTIONS.items():
            for folder in folders:
                level = folder.rstrip("/").split("/")[-1]
                names, _ = read_listing(folder)
                for name in names:
                    subjects.append({
                        "board": board,
                        "name": name,
                        "label": "{} {} > {}".format(board, level, name),
                        "url": list_url(folder + name + "/"),
                        "folder": folder + name + "/",
                    })
        self._subjects = subjects
        return subjects

    def find_subjects(self, query):
        return paperlib.find_in_subjects(query, self.all_subjects())

    def _walk(self, folder, start_year, end_year, session, depth, papers):
        """Adds the papers of a folder and its sub-folders"""
        folders, files = read_listing(folder)
        # "Mark-scheme", "Examiner-report": a hint for oddly named files
        hint = folder.rstrip("/").split("/")[-1].replace("-", " ")
        for url in files:
            paper = paperlib.parse_paper(url, hint)
            if paper is None:
                continue
            if session is not None:
                # the folder knows the exam session better than the file
                # name (mark schemes are dated weeks after the exam)
                paper["year"] = session[0]
                paper["season"] = session[1] or paper["season"]
            if start_year <= paper["year"] <= end_year:
                papers[paper["name"]] = paper

        if depth >= MAX_DEPTH:
            return
        for name in folders:
            found = folder_session(name)
            if found and not start_year <= found[0] <= end_year:
                continue
            self._walk(folder + name + "/", start_year, end_year,
                       found or session, depth + 1, papers)

    def get_papers(self, subject, start_year, end_year):
        papers = {}
        self._walk(subject["folder"], start_year, end_year, None, 0, papers)
        if not papers:
            raise Exception("No papers found in {}".format(subject["url"]))
        return papers
