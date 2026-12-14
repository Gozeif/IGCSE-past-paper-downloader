"""pastpapers.papacambridge.com: CIE (IGCSE, O Level, AS & A Level).

Each level page lists its subjects, each subject page lists one page per
exam session (igcse-mathematics-0580-2019-may-june), and each session page
links to its files. All files also live in one folder by their CIE name,
which lets this site fill in papers that failed to download elsewhere."""
import re
from urllib.parse import parse_qs, urljoin, urlparse

from . import papers as paperlib
from . import web
from .base import Provider

SITE_URL = "https://pastpapers.papacambridge.com/"
LEVELS = {
    "IGCSE": SITE_URL + "papers/caie/igcse",
    "O Level": SITE_URL + "papers/caie/o-level",
    "AS & A Level": SITE_URL + "papers/caie/as-and-a-level",
}
UPLOAD_URL = SITE_URL + "directories/CAIE/CAIE-pastpapers/upload/{}.pdf"
SESSION_RE = re.compile(r"-(?P<year>(?:19|20)\d{2})(?:-[a-z-]+)?/?$",
                        re.IGNORECASE)


def _base(soup, url):
    """Where the page's relative links point to (it has a <base> tag)"""
    base = soup.find("base", href=True)
    return urljoin(url, base["href"]) if base is not None else url


def file_link(base_url, href):
    """The real file behind a download_file.php?files=... link"""
    url = urljoin(base_url, href)
    parsed = urlparse(url)
    if parsed.path.endswith("download_file.php"):
        files = parse_qs(parsed.query).get("files")
        url = files[0] if files else None
    if url and urlparse(url).path.lower().endswith(".pdf"):
        return url
    return None


class PapaCambridge(Provider):
    name = "papacambridge"
    title = "PapaCambridge (pastpapers.papacambridge.com)"
    boards = "CIE"

    def __init__(self):
        self._subjects = None

    def all_subjects(self):
        """Every subject of every level (read once)"""
        if self._subjects is not None:
            return self._subjects

        subjects = {}
        for level, level_url in LEVELS.items():
            soup = web.get_soup(level_url)
            base = _base(soup, level_url)
            prefix = urlparse(level_url).path.rstrip("/") + "-"
            for link in soup.find_all("a", href=True):
                url = urljoin(base, link["href"]).split("#")[0]
                if not urlparse(url).path.startswith(prefix) or url in subjects:
                    continue
                name = link.get_text(" ", strip=True)
                if not name or SESSION_RE.search(url):
                    continue
                subjects[url] = {
                    "board": "CIE",
                    "name": name,
                    "label": "CIE {} > {}".format(level, name),
                    "url": url,
                }
        self._subjects = list(subjects.values())
        return self._subjects

    def find_subjects(self, query):
        return paperlib.find_in_subjects(query, self.all_subjects())

    def get_papers(self, subject, start_year, end_year):
        subject_url = subject["url"]
        soup = web.get_soup(subject_url)
        base = _base(soup, subject_url)
        prefix = urlparse(subject_url).path.rstrip("/") + "-"

        sessions = set()
        for link in soup.find_all("a", href=True):
            url = urljoin(base, link["href"]).split("#")[0]
            match = SESSION_RE.search(url)
            if (match and urlparse(url).path.startswith(prefix)
                    and start_year <= int(match["year"]) <= end_year):
                sessions.add(url)
        if not sessions:
            raise Exception("No exam sessions between {} and {} on {}".format(
                start_year, end_year, subject_url))

        papers = {}
        for session_url in sorted(sessions):
            page = web.get_soup(session_url)
            papers.update(paperlib.collect_papers(
                page, _base(page, session_url), start_year, end_year,
                file_link))
        if not papers:
            raise Exception("No papers found in {}".format(subject_url))
        return papers

    def url_for(self, paper):
        if paperlib.CIE_RE.fullmatch(paper["name"]):
            return UPLOAD_URL.format(paper["name"])
        return None
