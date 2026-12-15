"""HTTP helpers shared by all providers"""
import os
import time

import bs4
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config

SESSION = requests.Session()
SESSION.headers.update(config.HEADERS)

# Page requests (GET only) are retried when the connection drops or the
# site is briefly unavailable. File downloads have their own retries in
# download(), which also resume where the connection dropped.
_RETRY = Retry(total=3, connect=3, read=3, status=3, backoff_factor=1,
               status_forcelist=(429, 500, 502, 503, 504),
               allowed_methods=frozenset({"GET", "HEAD"}),
               raise_on_status=False)
SESSION.mount("https://", HTTPAdapter(max_retries=_RETRY))
SESSION.mount("http://", HTTPAdapter(max_retries=_RETRY))

# Files are fetched through a session without those retries, as
# download() retries (and resumes) them itself; stacking both would mean
# up to 4 x download_attempts waits of `timeout` seconds for a site that
# hangs. It shares the cookies (e.g. a site password) and headers.
DOWNLOAD_SESSION = requests.Session()
DOWNLOAD_SESSION.headers = SESSION.headers
DOWNLOAD_SESSION.cookies = SESSION.cookies

# A dropped or timed-out connection: worth trying again
NETWORK_ERRORS = (requests.ConnectionError, requests.Timeout,
                  requests.exceptions.ChunkedEncodingError)
# Server answers that may go away if we wait
RETRY_STATUSES = (429, 500, 502, 503, 504)
CHUNK_SIZE = 256 * 1024
# Seconds before the first retry; each further retry waits twice as long.
# A site that refuses us (busy, rate limiting, or closing the connection
# before replying) gets longer breaks, to outlast a typical rate limit
# window: 10, 20, 40, 80 s. Other drops: 2, 4, 8, 16 s.
FIRST_WAIT = 2
FIRST_WAIT_REFUSED = 10
MAX_WAIT = 300


class SiteBusy(requests.ConnectionError):
    """A 429/5xx answer; retry_after is the site's Retry-After in seconds,
    if it gave one"""

    def __init__(self, status, retry_after=None):
        super().__init__("HTTP {}".format(status))
        self.retry_after = retry_after


def _retry_after(response):
    """The Retry-After header in seconds (only the number-of-seconds form),
    or None"""
    value = (response.headers.get("Retry-After") or "").strip()
    return int(value) if value.isdigit() else None


def fetch(url, **kwargs):
    """GET through the shared session (keeps cookies such as a site
    password between requests)"""
    return SESSION.get(url, timeout=config.TIMEOUT, **kwargs)


def soup(html):
    """Parses html"""
    return bs4.BeautifulSoup(html, "lxml")


def get_soup(url):
    """Fetches and parses a page"""
    return soup(fetch(url).content)


def _looks_like_audio(data):
    """True if data starts like an mp3, m4a, wav or ogg file"""
    if data.startswith((b"ID3", b"RIFF", b"OggS")) or data[4:8] == b"ftyp":
        return True
    # a bare mp3 starts with a frame sync: 11 bits set
    return len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0


def looks_valid(data, ext=".pdf"):
    """True if data starts like a file of that kind (a pdf, or audio for an
    audio extension) rather than an error page"""
    if ext == ".pdf":
        return data.startswith(b"%PDF")
    return _looks_like_audio(data)


def describe_error(error):
    """A short description of a download error for the user"""
    if isinstance(error, requests.Timeout):
        return "the website took too long to answer"
    if "Read timed out" in str(error):   # a stall partway through a file
        return "the website stopped sending data"
    if str(error).startswith("HTTP "):   # raised by download() for 429/5xx
        return "the website is busy ({})".format(error)
    if any(sign in str(error) for sign in (
            "Failed to establish a new connection", "NameResolutionError",
            "getaddrinfo failed")):
        return "couldn't reach the website (check your internet connection)"
    if isinstance(error, requests.exceptions.ChunkedEncodingError) or (
            "Connection broken" in str(error)):
        return "the connection dropped partway through the file"
    if isinstance(error, requests.ConnectionError) and any(
            sign in str(error) for sign in (
                "Connection aborted", "RemoteDisconnected",
                "ConnectionResetError")):
        return "the website closed the connection before replying"
    if isinstance(error, NETWORK_ERRORS):
        return "the connection to the website dropped"
    return str(error) or type(error).__name__


def _megabytes(size):
    return "{:.1f} MB".format(size / 1024 / 1024)


def download(url, path, ext=".pdf", attempts=None):
    """Saves url to path, streaming it to disk. If the connection drops it
    waits and continues from where it stopped (or starts over if the site
    can't resume), up to `attempts` tries. Returns None when the file is
    complete and is really a pdf (or audio for an audio ext), else a short
    description of what went wrong. path is left behind only on success."""
    attempts = attempts or config.DOWNLOAD_ATTEMPTS
    if os.path.exists(path):
        os.remove(path)

    problem = None
    for attempt in range(1, attempts + 1):
        have = os.path.getsize(path) if os.path.exists(path) else 0
        headers = {"Range": "bytes={}-".format(have)} if have else {}
        try:
            with DOWNLOAD_SESSION.get(url, stream=True,
                                      timeout=config.TIMEOUT,
                                      headers=headers) as response:
                if have and response.status_code == 416:
                    break  # nothing left to fetch: the file is complete
                if response.status_code in RETRY_STATUSES:
                    raise SiteBusy(response.status_code,
                                   _retry_after(response))
                if response.status_code not in (200, 206):
                    problem = "HTTP {}".format(response.status_code)
                    break
                # 206: the site resumed; 200: it sent the whole file again
                mode = "ab" if response.status_code == 206 else "wb"
                with open(path, mode) as file:
                    for chunk in response.iter_content(CHUNK_SIZE):
                        file.write(chunk)
            problem = None
            break
        except NETWORK_ERRORS as error:
            problem = describe_error(error)
            if attempt == attempts:
                problem = "{} ({} tries)".format(problem, attempts)
                break
            refused = isinstance(error, SiteBusy) or problem.startswith(
                "the website closed the connection")
            wait = (FIRST_WAIT_REFUSED if refused else FIRST_WAIT) * 2 ** (
                attempt - 1)
            if getattr(error, "retry_after", None):
                wait = max(wait, error.retry_after)
            wait = min(wait, MAX_WAIT)
            have = os.path.getsize(path) if os.path.exists(path) else 0
            print("  {}, trying again in {} s{}".format(
                problem, wait,
                " ({} so far)".format(_megabytes(have)) if have else ""))
            time.sleep(wait)

    if problem is None:
        with open(path, "rb") as file:
            head = file.read(16)
        if not looks_valid(head, ext):
            problem = "not a PDF" if ext == ".pdf" else "not an audio file"
    if problem is not None and os.path.exists(path):
        os.remove(path)
    return problem
