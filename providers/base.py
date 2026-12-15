"""What every provider (past paper website) offers"""


class Provider:
    """A website papers can be downloaded from.

    A subject is a dict with "board", "name", "label" (shown to the user)
    and "url". A paper is a dict made by papers.make_paper."""

    #: name used in settings.txt and at the prompt
    name = ""
    #: shown to the user
    title = ""
    #: exam boards the site has, shown to the user
    boards = ""

    def find_subjects(self, query):
        """Subjects matching a paper code or a name"""
        raise NotImplementedError

    def get_papers(self, subject, start_year, end_year):
        """{name: paper} of a subject between start and end year. Raises an
        exception if the subject page has no papers at all."""
        raise NotImplementedError

    def file_candidates(self, paper):
        """(url, ext) pairs to try, in order, to download one of this
        provider's files (a pdf, or audio). The first that downloads as a
        valid file of its ext is used."""
        yield paper["url"], paper["ext"]

    def url_for(self, paper):
        """Where this site keeps a paper found on another site (by its file
        name), or None if it can't tell. Used to fill in failed downloads."""
        return None
