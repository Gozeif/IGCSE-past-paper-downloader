"""dynamicpapers.com: CIE, Edexcel, AQA and OCR. Subject pages are
password protected (the site hands the password out for free)."""
import re
from urllib.parse import urljoin, urlparse

import requests

import config
from . import papers as paperlib
from . import web
from .base import Provider

# Paper pages: /paper/2026/11/<name>/, whose file is usually
# /wp-content/uploads/2026/11/<name>.pdf (or .mp3 for listening audio)
PAPER_PAGE_RE = re.compile(
    r"/paper/(?P<yyyy>\d{4})/(?P<mm>\d{2})/(?P<slug>[^/]+)/?$")


def _board_of(url):
    """Board name of a subject page url, or None if it isn't one"""
    path = urlparse(url).path.rstrip("/")
    return next((name for name, prefix in config.BOARD_PATHS.items()
                 if prefix in url and path != prefix.rstrip("/")), None)


def _link_text(link):
    """Visible text of a menu link, without the "Expand" title of its
    dropdown arrow icon"""
    text = "".join(piece for piece in link.find_all(string=True)
                   if piece.find_parent(["svg", "title"]) is None)
    return " ".join(text.split())


def parse_subjects(soup):
    """Reads every subject link out of the site menu"""
    # The home page repeats subject links in several places (pop-ups, a
    # directory, the footer, the mobile menu); the header menu is the one
    # with the full Board > Level > Subject structure.
    menu = soup.select_one("nav.main-navigation") or soup

    subjects = {}
    for link in menu.find_all("a", href=True):
        url = urljoin(config.SITE_URL, link["href"])
        board = _board_of(url)
        if board is None:
            continue

        item = link.find_parent("li")
        if item is not None and item.find("ul") is not None:
            continue  # a menu category (has sub-items), not a subject

        name = _link_text(link)
        if not name or url in subjects:
            continue

        parts = []
        for parent in reversed(link.find_parents("li")):
            anchor = parent.find("a")
            if anchor is not None:
                parts.append(_link_text(anchor))

        subjects[url] = {
            "board": board,
            "name": name,
            "label": " > ".join(part for part in parts if part),
            "url": url,
        }
    return list(subjects.values())


def search_subjects(query):
    """Asks the site's own search for subject pages matching a code or
    name. Returns None if the search is not available."""
    try:
        response = web.SESSION.get(config.SEARCH_URL, params={"q": query},
                                   timeout=config.TIMEOUT)
        items = response.json().get("items", [])
    except (requests.RequestException, ValueError, AttributeError):
        return None

    subjects = {}
    for item in items:
        url = item.get("url") or ""
        board = _board_of(url)
        if board is None or url in subjects:
            continue
        if item.get("paper") or item.get("missing"):
            continue  # a single paper, not a subject page
        name = item.get("title") or url
        subjects[url] = {
            "board": board,
            "name": name,
            "label": " > ".join(p for p in (item.get("board"), name) if p),
            "url": url,
        }
    return list(subjects.values())


# --------------------------------------------------------------------------
# Site password
# --------------------------------------------------------------------------
def _is_locked(soup):
    """True if the page is showing WordPress' password form"""
    return soup.find("input", attrs={"name": "post_password"}) is not None


def fetch_site_password(soup):
    """The password the locked page hands out with its "Get the password"
    button, or None if the page has no such button or it fails"""
    box = soup.select_one(".dp-pw[data-id][data-ajax]")
    if box is None:
        return None
    try:
        response = web.SESSION.post(
            urljoin(config.SITE_URL, box["data-ajax"]),
            data={"action": "dp_pw_get", "id": box["data-id"]},
            timeout=config.TIMEOUT,
        )
        answer = response.json()
        if answer.get("success"):
            return str(answer["data"]["pw"]).strip() or None
    except (requests.RequestException, ValueError, KeyError, TypeError,
            AttributeError):
        pass
    return None


def get_password(soup=None):
    """Site password from the environment or settings.txt, else the one the
    site hands out, else asked for once"""
    if not config.SITE_PASSWORD and config.AUTO_PASSWORD and soup is not None:
        config.SITE_PASSWORD = fetch_site_password(soup)
        if config.SITE_PASSWORD:
            print("Got the site password from dynamicpapers.com")
    if not config.SITE_PASSWORD:
        config.SITE_PASSWORD = input("Site password: ").strip()
    return config.SITE_PASSWORD


def _unlock(url, password):
    """Sends the WordPress password form: POST it with the page as Referer;
    the response sets a cookie on the session which unlocks pages with that
    password. Returns the page afterwards."""
    web.SESSION.post(
        config.POSTPASS_URL,
        data={"post_password": password, "redirect_to": url},
        headers={"Referer": url},
        timeout=config.TIMEOUT,
    )
    return web.get_soup(url)


def get_page(url):
    """Fetches a page, entering the site password if the page is protected"""
    soup = web.get_soup(url)
    if not _is_locked(soup):
        return soup

    soup = _unlock(url, get_password(soup))
    if _is_locked(soup) and config.AUTO_PASSWORD:
        # the saved password may be out of date: try the site's current one
        fresh = fetch_site_password(soup)
        if fresh and fresh != config.SITE_PASSWORD:
            print("The saved password did not work, using the site's "
                  "current one")
            config.SITE_PASSWORD = fresh
            soup = _unlock(url, fresh)
    if _is_locked(soup):
        raise Exception("{} is still locked - is the password correct for "
                        "this page?".format(url))
    return soup


# --------------------------------------------------------------------------
# Papers
# --------------------------------------------------------------------------
# Type codes of listening audio, whose paper pages hold an mp3, not a pdf
AUDIO_TYPES = {"sf", "su"}


def paper_link(base_url, href):
    """A link to a pdf or audio file, or to a paper page that shows one"""
    url = urljoin(base_url, href)
    if paperlib.extension_of(url) or PAPER_PAGE_RE.search(urlparse(url).path):
        return url
    return None


def file_url(url, ext=".pdf"):
    """The file of a paper page (derived from its address), or the url as
    is"""
    parsed = urlparse(url)
    match = PAPER_PAGE_RE.search(parsed.path)
    if match is None:
        return url
    return "{}://{}/wp-content/uploads/{}/{}/{}{}".format(
        parsed.scheme, parsed.netloc, match["yyyy"], match["mm"],
        match["slug"], ext)


class DynamicPapers(Provider):
    name = "dynamicpapers"
    title = "Dynamic Papers (dynamicpapers.com)"
    boards = "CIE, Edexcel, AQA, OCR"

    def find_subjects(self, query):
        """The site's search first, the subjects in its menu if the search
        finds nothing"""
        matches = search_subjects(query)
        if not matches:
            soup = web.get_soup(config.SITE_URL)
            matches = paperlib.find_in_subjects(query, parse_subjects(soup))
        return matches

    def get_papers(self, subject, start_year, end_year):
        subject_url = subject["url"]
        soup = get_page(subject_url)
        # only the page's own content, not links to other papers in the menus
        soup = soup.select_one("main") or soup
        papers = paperlib.collect_papers(soup, subject_url, start_year,
                                         end_year, paper_link)

        if not papers:
            # Maybe the subject page only links to per-year pages: follow those
            seen = {subject_url}
            for link in soup.find_all("a", href=True):
                href = link.get("href")
                if not isinstance(href, str):
                    continue
                url = urljoin(subject_url, href)
                if url in seen or not url.startswith(subject_url):
                    continue
                seen.add(url)

                year = (paperlib.YEAR_RE.search(link.get_text())
                        or paperlib.YEAR_RE.search(url))
                if year and not start_year <= int(year.group()) <= end_year:
                    continue
                papers.update(paperlib.collect_papers(
                    get_page(url), url, start_year, end_year, paper_link))

        if not papers:
            with open(config.DEBUG_HTML_FILE, "w", encoding="utf-8") as file:
                file.write(str(soup))
            raise Exception(
                "No papers found in {}. The page layout may differ from what "
                "the script expects - see {}".format(subject_url,
                                                     config.DEBUG_HTML_FILE))

        # A paper page doesn't say what it holds: listening audio (CIE "sf"
        # files) is an mp3, everything else a pdf
        for paper in papers.values():
            if (paper["type"] in AUDIO_TYPES
                    and PAPER_PAGE_RE.search(urlparse(paper["url"]).path)):
                paper["ext"] = ".mp3"
                paper["folder"] = paperlib.folder_for(paper["type"], ".mp3")
        return papers

    def fetch_file(self, paper):
        """A paper page is tried at its usual file address first; if that
        fails, the page is opened to find its file. If the page's file is of
        another kind than expected (e.g. .m4a audio), paper["ext"] and
        paper["folder"] are updated to match."""
        url = paper["url"]
        direct = file_url(url, paper["ext"])
        response = web.fetch(direct)
        if web.is_valid(response, paper["ext"]) or direct == url:
            return response

        links = []
        for link in get_page(url).find_all("a", href=True):
            found = urljoin(url, link["href"])
            ext = paperlib.extension_of(found)
            if ext and found not in links:
                links.append(found)
        # the expected kind first, then any other file on the page
        links.sort(key=lambda found: paperlib.extension_of(found)
                   != paper["ext"])
        for found in links:
            ext = paperlib.extension_of(found)
            candidate = web.fetch(found)
            if web.is_valid(candidate, ext):
                if ext != paper["ext"]:
                    paper["ext"] = ext
                    paper["folder"] = paperlib.folder_for(paper["type"], ext)
                return candidate
        return response
