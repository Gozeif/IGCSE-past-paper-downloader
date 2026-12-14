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


def is_pdf(response):
    """True if a response is a successfully downloaded pdf"""
    return response.status_code == 200 and response.content.startswith(b"%PDF")
