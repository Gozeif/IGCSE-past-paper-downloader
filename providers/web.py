"""HTTP helpers shared by all providers"""
import bs4
import requests

import config

SESSION = requests.Session()
SESSION.headers.update(config.HEADERS)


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


def is_valid(response, ext=".pdf"):
    """True if a response is a successfully downloaded file of that kind (a
    pdf, or audio for an audio extension) rather than an error page"""
    if response.status_code != 200:
        return False
    if ext == ".pdf":
        return response.content.startswith(b"%PDF")
    return _looks_like_audio(response.content)


def is_pdf(response):
    """True if a response is a successfully downloaded pdf"""
    return is_valid(response, ".pdf")
