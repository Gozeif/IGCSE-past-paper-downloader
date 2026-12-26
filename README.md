# IGCSE Past Paper Downloader

A command-line tool that bulk-downloads past papers, mark schemes and their
supporting files (inserts, listening audio and transcripts, ...) for a subject
across a range of years, sorted into a folder per kind of file, and can merge
the question papers into a single PDF and rename the files by a scheme of your
own. Supports CIE, Edexcel, AQA and OCR.

Papers are scraped from three sites, with automatic fallback between them:

| Provider | Site | Boards | Notes |
|---|---|---|---|
| `dynamicpapers` | [dynamicpapers.com](https://dynamicpapers.com/) | CIE, Edexcel, AQA, OCR | Password-protected; the free password is fetched automatically |
| `papacambridge` | [pastpapers.papacambridge.com](https://pastpapers.papacambridge.com/) | CIE | |
| `xtremepapers` | [papers.xtremepape.rs](https://papers.xtremepape.rs/) | CIE, Edexcel | |

Forked from [ThundR67/IGCSE-past-paper-downloader](https://github.com/ThundR67/IGCSE-past-paper-downloader).

## What's new in v3.3

- Rename a subject's downloaded files with your own naming scheme, e.g.
  `{code}_{type}_{skill}_{month}{yy}` gives `9280_QP_Listening_Nov19`. New
  names are previewed first, and renames can be undone (see
  [Renaming files](#renaming-files))
- The exclude prompt accepts types of file, such as `sf` for listening audio,
  as well as paper numbers, and says when a code matches nothing
- Codes can be separated by commas, at the prompt and in `skip_types`
- `sf` covers all listening audio, including AQA's
- New `settings.txt` sections: `[labels]` and `[rename_schemes]`. Existing
  files keep working without them

## What's new in v3.2

- Downloads survive a dropped, stalled or refused connection: the program
  waits and continues where it stopped instead of skipping the file, and
  says what went wrong (the site closed the connection, stopped sending
  data, is busy, ...)
- Files are fetched in 16 MB pieces, with a progress line for big ones, so
  long downloads such as 120 MB listening audio hold up on shaky
  connections
- Big batches go easier on the site: a short pause between files, longer
  waits when a site refuses, and `Retry-After` is honoured
- New settings: `download_attempts` and `delay_between_files`

## What's new in v3.1

- Each kind of file gets its own folder (inserts, transcripts, grade
  thresholds, ...). Before, everything that wasn't a mark scheme went into
  `question_papers` and was merged with the question papers. Files that an
  earlier version put there are moved automatically.
- Listening audio (MP3) is downloaded
- AQA/OCR grade boundaries, inserts and transcripts are recognised

## What's new in v3

- Updated for the dynamicpapers.com redesign (v2 no longer finds anything there)
- PapaCambridge and XtremePapers providers, with fallback between providers
- Automatic dynamicpapers.com password
- OCR subjects

## Install

**Windows:** grab `IGCSE-Downloader.exe` from [Releases](../../releases) and run it
from a folder of its own. It's a standalone PyInstaller build. It isn't code
signed, so SmartScreen will warn on first run.

**From source** (Python 3.9+):

```sh
git clone https://github.com/Gozeif/IGCSE-past-paper-downloader.git
cd IGCSE-past-paper-downloader
python -m venv .venv
.venv\Scripts\activate          # or: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Usage

The tool is interactive. A typical download:

```
$ python main.py
IGCSE Past Paper Downloader v3.3

Do You Want To Download, Merge Or Rename Past Papers (download, merge or rename): download
Paper Code (e.g. 0580, 9709, 9280, 4MA1 - or a name like 'edexcel maths'): 0580
Start Year: 2024
End Year: 2024
Do you want to exclude certain papers or types of file (yes or no): no
Websites to download from:
  [1] Dynamic Papers (dynamicpapers.com) - CIE, Edexcel, AQA, OCR
  [2] PapaCambridge (pastpapers.papacambridge.com) - CIE
  [3] XtremePapers (papers.xtremepape.rs) - CIE, Edexcel
Website (number or name, or Enter for auto):
Looking on Dynamic Papers (dynamicpapers.com)...
Using: Cambridge IGCSE > Maths (0580 / 0980) (https://dynamicpapers.com/...)
Got the site password from dynamicpapers.com
Found 72 files on dynamicpapers
Downloading 0580_m24_ms_12
...
```

- **Subject:** a syllabus code (`0580`, `9709`, `4MA1`) or words from the
  subject name (`edexcel maths`). When several subjects match, you can pick
  one, several (`1,3`) or `all`.
- **Excluding files:** answer `yes` to skip paper numbers or types of file per
  season, e.g. `51 52 53` to drop the CIE Physics practicals or `sf` to drop
  the listening audio. To always skip a type, use `skip_types` (see below).
- **Website:** Enter uses the `provider` setting (default `auto`). You can also
  give a number or a provider name.
- Re-running is idempotent: files that already exist are skipped.

`merge` concatenates a subject's question papers (oldest first; nothing from
the other folders) into `MERGED/merged.pdf`.

Output layout, one folder per kind of file (only the ones a subject has are
created):

```
IGCSE downloads/
  0510/
    question_papers/            2024_0510_w24_qp_21.pdf ...
    mark_scheme/                2024_0510_w24_ms_21.pdf ...
    audio/                      2024_0510_w24_sf_21.mp3 ...   listening audio
    transcripts/                2024_0510_w24_qr_21.pdf ...   listening transcripts
    inserts/                    inserts and resource booklets
    speaking/                   speaking test notes and role-play cards
    confidential_instructions/  practical and exam setup instructions
    pre_release/                pre-release material
    examiner_reports/           (skipped by default)
    grade_thresholds/           (skipped by default)
    specimens/                  specimen papers
    other/                      anything else (syllabuses, statistics, ...)
    MERGED/merged.pdf
```

The folder comes from the file's type code (the `qr` in `0510_w24_qr_21.pdf`)
via `TYPE_FOLDERS` in `config.py`, or, for files without CIE/Edexcel-style
names, from words in the name and the page (insert, transcript, grade
boundaries, ...). Audio is downloaded as MP3 alongside the PDFs; listening
audio files are large (40 to 120 MB each), so add `sf` to `skip_types` if you
don't want them.

Files are downloaded in pieces of 16 MB, each its own request, with a progress
line for anything bigger. A dropped, stalled or refused request is retried and
only repeats the piece it happened in (see `download_attempts` below), so a
shaky connection, or antivirus that holds up long downloads, doesn't lose a
big file.

## Renaming files

`rename` gives a subject's downloaded files names of your choice. Pick one of
the ready-made schemes, or write your own from these parts:

| Part | Example | |
|---|---|---|
| `{code}` | `9280` | Syllabus code |
| `{type}` | `QP` | Kind of file: `QP`, `MS`, `IN`, `Audio`, `Transcript`, ... |
| `{paper}` | `12`, `1H` | Paper and variant number |
| `{skill}` | `Listening` | Skill tested (language subjects) |
| `{month}`, `{mm}` | `Nov`, `11` | CIE names only give the season, shown as `Mar`, `Jun` or `Nov` |
| `{yy}`, `{year}` | `19`, `2019` | |
| `{original}` | | The name before renaming |

For example, `{code}_{type}_{skill}_{month}{yy}` turns
`2019_9280-L-QP-InternationalEnglishasaSecondLanguage-G-7Nov19-07-00-GMT` into
`9280_QP_Listening_Nov19`. Names can't contain periods; the program takes care
of the file extension.

All new names are shown before anything is renamed. Files that lack a part of
the scheme, or that would get the same name as another file, are left alone
and listed. To go back to the old names, run `rename` again and choose `undo`
(this needs the `rename_log.json` in the subject's folder).

Rename as the last step. Renamed files are downloaded again if you download
the same years again, and `merge` goes by file name, so it may no longer put
the oldest paper first. To add papers later: undo, download, merge, rename. If
you download again without undoing, the next rename replaces the earlier copies
with the new ones.

## Providers and fallback

With `auto`, providers are tried in `provider_order` until one finds the subject
and returns papers for the requested years. A provider that is down, has
changed its layout, or doesn't carry the subject is skipped.

Independently of that, each file that fails to download is retried on the other
providers via `Provider.url_for()`. Currently only PapaCambridge implements it,
for CIE papers, which share the same file names everywhere (e.g.
`0580_s24_qp_12`). Because file names are the same across providers, you can
switch providers between runs without getting duplicates.

## Configuration

`settings.txt` is created next to the program (the exe or `main.py`) on first
run:

```ini
[settings]
password =
auto_password = yes
provider = auto
provider_order = dynamicpapers papacambridge xtremepapers
downloads_folder = IGCSE downloads
skip_types = ir gt er pef
remove_blank_pages = yes
timeout = 60
download_attempts = 5
delay_between_files = 1
```

| Key | Description |
|---|---|
| `password` | dynamicpapers.com password. Usually unnecessary (see `auto_password`) |
| `auto_password` | Fetch the site's free password when none is set or the saved one is rejected |
| `provider` | Default answer to the website prompt: `auto` or a provider name |
| `provider_order` | Order for `auto`. Providers not listed are appended |
| `downloads_folder` | Relative to the program, or an absolute path |
| `skip_types` | Type codes to ignore, separated by spaces or commas: `er` examiner report, `gt` grade thresholds, `pef` Edexcel examiner feedback, `ir`/`ci` confidential instructions, `sf` listening audio (of any board), `qr` transcripts, `in` inserts, `tn`/`rp` speaking tests, ... Empty means download everything |
| `remove_blank_pages` | Strip pages containing "BLANK PAGE" from downloaded and merged PDFs |
| `timeout` | HTTP timeout in seconds |
| `download_attempts` | Failed requests in a row (that got almost none of the file) before a file is given up. Each retry continues where the last one stopped, waiting 2, 4, 8, ... seconds, or 10, 20, 40, ... seconds when the site refuses (busy, rate limiting, or closing the connection before replying), or longer if it sends `Retry-After` (up to 5 minutes) |
| `delay_between_files` | Seconds to pause after each downloaded file, so big batches go easy on the site. Raise it if a site keeps refusing you |

Two more sections are used by `rename`. `[labels]` sets the words for the skill
letters and type codes in file names (`L = Listening`, `MS = Mark Scheme`); add
a section such as `[labels 9280]` for words that only apply to one subject.
`[rename_schemes]` holds the last scheme used for each subject. A
`settings.txt` from an older version works without them.

The `DYNAMICPAPERS_PASSWORD` environment variable (or a `.env` file next to the
program) takes precedence over `password`.

Lower-level options live in `config.py`: the dynamicpapers.com board paths
(`BOARD_PATHS`), the Edexcel code-to-name map (`EDEXCEL_CODES`), the folder for
each type code (`TYPE_FOLDERS`), the audio extensions that are downloaded
(`AUDIO_EXTENSIONS`), folder names and prompts.

## Project layout

```
main.py                  prompts, provider selection/fallback, download to disk, merge
rename.py                reading names, naming schemes, preview, rename and undo
config.py                defaults, settings.txt template, prompts
providers/
  __init__.py            provider registry (PROVIDERS)
  base.py                Provider interface
  papers.py              file-name parsing (year, season, type, variant)
  web.py                 shared requests session
  dynamicpapers.py
  papacambridge.py
  xtremepapers.py
tests/                   python -m unittest discover tests
```

Papers are plain dicts (`name`, `url`, `ext`, `year`, `season`, `type`,
`variant`, `folder`); `ext` is `.pdf` or an audio extension such as `.mp3`. Seasons are single letters that sort chronologically:
`j` (Jan), `m` (Mar), `s` (May/Jun), `r` (Aug), `w` (Oct/Nov), and `x` when the
season is unknown.

### Adding a provider

Subclass `providers.base.Provider`, then register an instance in
`providers/__init__.py`:

```python
class MySite(Provider):
    name = "mysite"                  # used in settings.txt and at the prompt
    title = "My Site (mysite.com)"
    boards = "CIE"

    def find_subjects(self, query):
        """-> [{"board", "name", "label", "url"}, ...]"""

    def get_papers(self, subject, start_year, end_year):
        """-> {name: paper}; build papers with papers.parse_paper()/make_paper()"""

    # optional
    def file_candidates(self, paper): ...  # (url, ext) pairs to try; default: paper["url"]
    def url_for(self, paper): ...    # this site's URL for another site's paper, or None
```

`papers.collect_papers()` handles most pages: give it a soup and a function that
maps each link to a paper URL, or to `None` for links that aren't papers (by
default, links to PDF and audio files are papers).

## Releasing

Release builds are automated by
[`build-exe.yml`](.github/workflows/build-exe.yml). Don't attach an exe
yourself:

1. Push the changes to `master`. Optionally bump `VERSION` in `config.py` and
   the "What's new" notes in this README, so running from source matches.
2. On GitHub, go to Releases → **Draft a new release**, enter a new tag such as
   `v3.2` (targeting `master`), write the notes and click **Publish release**.
3. Within a couple of minutes the workflow builds the exe on Windows from that
   tag, smoke-tests it, and attaches `IGCSE-Downloader.exe` and
   `IGCSE-Downloader.exe.sha256` to the release.

What triggers the workflow:

| Action | Builds? |
|---|---|
| Publishing a release (including a pre-release, or publishing a draft) | Yes, and attaches the exe to it |
| Pushing a tag on its own, saving a draft, editing a release | No |
| Actions tab → Build exe → **Run workflow** | Yes, as a downloadable artifact only; no release is touched |

The exe's version comes from the tag: `v3.2` builds an exe that reports `v3.2`,
whatever `VERSION` says in `config.py` (that value is only used when running
from source, and by manual runs). Use tags like `v3.2` or `v4`; a tag that
doesn't start with a version number fails the build.

If the build fails, the release stays up without an exe and the failed run is
on the Actions tab. If the failure wasn't caused by the code (a network
error, say), use **Re-run jobs** on that run. Re-running builds the same tagged
commit, so if the code needs fixing, delete the release and its tag, push the
fix, and publish the release again.

To try a build before releasing, run the workflow by hand and download the
artifact from the run's page.

## Building the exe locally

```sh
python -m venv .venv-build
.venv-build\Scripts\activate
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --name IGCSE-Downloader main.py
```

The output is `dist\IGCSE-Downloader.exe`. Build it as a console app (no
`--noconsole`). If PyInstaller misses dependencies, add
`--collect-submodules fontTools` or `--collect-all lxml`. If antivirus objects to
the single-file build, use `--onedir`.

## Troubleshooting

| Message | Meaning |
|---|---|
| `no subject matches '...'` | The provider has no subject matching the query. Try a name, or another provider. For Edexcel codes, add the subject to `EDEXCEL_CODES` |
| `No website had papers for '...'` | Every provider failed; the per-provider reasons are listed |
| `... is still locked` | dynamicpapers.com rejected the password and a fresh one couldn't be fetched |
| `No papers found in ... see debug_page.html` | Page layout not recognised, probably a site change. The fetched HTML is saved to `debug_page.html`; please [open a bug report](../../issues/new?template=bug_report.yml) and attach it (zipped or renamed to `.txt`, since GitHub doesn't accept `.html`) |
| `..., trying again in N s` | A download hit a network problem; the program waits and continues where it stopped. The reason says where it happened: `the website closed the connection before replying` (refused before sending anything, e.g. a busy server or something on your network), `the connection dropped partway through the file`, `the website stopped sending data`, or `the website is busy (HTTP 503)` |
| `failed (... (5 tries)), skipping` | The problem kept happening. Re-run later (only missing files are fetched), choose another website, or raise `download_attempts`. If it happens during a big batch, the site is probably limiting you: raise `delay_between_files` (e.g. to 5) |
| `couldn't reach the website` | No connection to the site at all: check your internet connection, or choose another website |
| `N file(s) could not be downloaded` | Those files failed on every provider; re-run to retry only them |
| `fontTools is required ...` | Install `fonttools`. Without it, some blank pages may not be detected |

## Disclaimer

The papers are copyright of their exam boards and are hosted by the sites above.
Intended for personal study. Please be considerate with request volume.

## License

MIT, see [LICENSE](LICENSE).
