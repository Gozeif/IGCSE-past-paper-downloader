# IGCSE Past Paper Downloader

Download past papers and mark schemes for a whole subject in one go, then
optionally merge them into a single PDF. Papers come from one of three
websites, and if one of them is down or has changed, the program moves on
to the next:

| Website | Exam boards | Password |
|---|---|---|
| [dynamicpapers.com](https://dynamicpapers.com/) | CIE, Edexcel, AQA, OCR | yes, fetched automatically |
| [PapaCambridge](https://pastpapers.papacambridge.com/) | CIE | no |
| [XtremePapers](https://papers.xtremepape.rs/) | CIE, Edexcel | no |

> Forked from [ThundR67/IGCSE-past-paper-downloader](https://github.com/ThundR67/IGCSE-past-paper-downloader)
> and rewritten to use dynamicpapers.com.

## What's new in v3

- Works with the redesigned dynamicpapers.com (new menu, search and paper
  pages). Version 2 can no longer find subjects or papers on the site.
- Choose the website to download from, or let the program try each one in
  turn (`auto`). A file that fails to download is fetched from another
  website when that website has the same file.
- dynamicpapers.com's free password is fetched automatically, so you no
  longer need to look it up.
- OCR subjects on dynamicpapers.com.

## Features

- Download a subject's question papers and mark schemes between a start and end year
- Three websites to choose from, with automatic fallback when one fails
- Look a subject up by paper code (`0580`, `9709`, `4MA1`, ...) or by name (`edexcel maths`)
- Exclude paper variants you don't need, for example the practical papers
- Skips files you already downloaded, so you can re-run it safely
- Removes "BLANK PAGE" pages from PDFs (can be turned off)
- Merge all of a subject's question papers into one PDF
- A `settings.txt` file for your password and preferences
- Can be built into a single Windows `.exe`

## Getting started

There are two ways to run it.

**Windows exe:** download `IGCSE-Downloader.exe` from the
[Releases](../../releases) page, put it in a folder of its own and double-click
it. Nothing else needs to be installed. Windows may warn about an unknown
publisher the first time, see [Troubleshooting](#troubleshooting).

**From source:** you need Python 3.9 or newer.

```
pip install -r requirements.txt
python main.py
```

The first time you run it, the program creates a `settings.txt` file next to
itself (next to the exe, or next to `main.py`) and then carries on as normal.

## Settings

Your password and preferences live in `settings.txt`, in the same folder as the
program. Open it in Notepad, change what you need and save it. The changes apply
the next time you start the program.

```
[settings]
password =
auto_password = yes
provider = auto
provider_order = dynamicpapers papacambridge xtremepapers
downloads_folder = IGCSE downloads
skip_types = ir gt er pef
remove_blank_pages = yes
timeout = 60
```

| Setting | What it does | Default |
|---|---|---|
| `password` | The password for dynamicpapers.com. Leave it empty to use the free password the site hands out | empty |
| `auto_password` | `yes` or `no`: when no password is set (or the saved one stops working), get the site's current password automatically. With `no` you are asked for it | `yes` |
| `provider` | The website suggested when you download: `auto`, `dynamicpapers`, `papacambridge` or `xtremepapers`. You can pick another one each time | `auto` |
| `provider_order` | The order `auto` tries the websites in, separated by spaces. Websites you leave out are tried last | `dynamicpapers papacambridge xtremepapers` |
| `downloads_folder` | Where papers are saved. A plain name is created next to the program, or give a full path such as `D:\Papers` | `IGCSE downloads` |
| `skip_types` | File types that are never downloaded (examiner reports, grade thresholds, ...), separated by spaces. Leave empty to download everything | `ir gt er pef` |
| `remove_blank_pages` | `yes` or `no`: remove "BLANK PAGE" pages from downloaded and merged PDFs | `yes` |
| `timeout` | Seconds to wait for the site before giving up on a request | `60` |

Lines starting with `#` are comments. A setting you delete falls back to its
default. If the file can't be read, the program tells you what is wrong.

### Websites

When you download, the program lists the websites and asks which one to use.
Press Enter to use the `provider` from `settings.txt` (`auto` unless you
changed it), or type a number or name.

- **auto** looks for the subject on each website in turn (in the order of
  `provider_order`) and downloads from the first one that has papers for the
  years you asked for. If a website is down, has changed its layout, or
  doesn't have the subject, the next one is tried.
- **A single website** downloads only from that one.

Either way, if a single file fails to download, the program tries to get the
same file from another website. This works for CIE papers, which have the same
file name everywhere. Files from different websites end up in the same folders,
and files you already have are skipped, so you can switch websites between runs.

PapaCambridge and XtremePapers only have CIE (and, for XtremePapers, Edexcel)
papers, so AQA and OCR subjects come from dynamicpapers.com only.

### The site password

The subject pages on dynamicpapers.com are password protected, but the site
gives the password out for free. The program looks for the password in this
order:

1. The `DYNAMICPAPERS_PASSWORD` environment variable
2. The `password` line in `settings.txt`
3. The password the site hands out (its "Get the password" button), unless
   `auto_password = no`
4. If none of these work, it asks you

If a saved password stops working (the site changes it every so often), the
program uses the site's current one instead.

The other websites don't need a password.

The password is stored as plain text in `settings.txt`, so don't share that file.

To use the environment variable instead:

```
# PowerShell, this session only
$env:DYNAMICPAPERS_PASSWORD = "your-password-here"

# bash / zsh
export DYNAMICPAPERS_PASSWORD="your-password-here"
```


## Usage

Start the program and answer the prompts.

### Download

1. Type `download` when asked whether to download or merge.
2. Enter a paper code or a subject name, for example `0580`, `9709`, `4MA1` or
   `edexcel maths`. If more than one subject matches, pick one (or several, or
   `all`) from the list.
3. Enter the start year and the end year.
4. Say `yes` if you want to exclude certain papers, then answer for each season
   (summer, mid-year (March), winter) and enter the variant codes to skip,
   separated by spaces. For example, to skip CIE practical papers in
   Physics, enter `51 52 53` for summer and winter, and `52` for March.
5. Choose the website: press Enter for `auto`, or type a number or name (see
   [Websites](#websites)).
6. The papers download into the `IGCSE downloads` folder.

### Merge

1. Type `merge` when asked whether to download or merge.
2. Enter the same code or name you used to download. The papers must already be
   downloaded.
3. All question papers for that subject are merged, oldest first, into one PDF.

Mark schemes are not included in the merged file.

## Where files end up

Everything is saved in the `IGCSE downloads` folder next to the program (or the
folder you set in `settings.txt`):

```
IGCSE downloads/
  <code>/
    question_papers/    2019_0580_s19_qp_12.pdf, ...
    mark_scheme/        2019_0580_s19_ms_12.pdf, ...
    MERGED/
      merged.pdf        created by the merge step
```

The folder is named after what you typed, so use the same text when merging.

## More configuration

Options you are less likely to need are in `config.py` (when running from source):

| Setting | What it does |
|---|---|
| `BOARD_PATHS` | Which parts of the dynamicpapers.com menu count as subjects, and which board they belong to |
| `EDEXCEL_CODES` | Maps Edexcel codes such as `4MA1` to the subject's name on each website. Add your own lines for subjects that are missing |
| `SEASONS` | The seasons you can filter by |
| The folder and file names | The names of the `question_papers`, `mark_scheme` and `MERGED` folders |

## How it's organised

| File | What it does |
|---|---|
| `main.py` | The prompts, choosing a website, downloading to disk and merging |
| `config.py` | Defaults, settings template and prompts |
| `providers/` | One file per website (`dynamicpapers.py`, `papacambridge.py`, `xtremepapers.py`), plus shared code: `base.py` (what a website provides), `papers.py` (working out year, season and type from file names) and `web.py` (the HTTP session) |

To add a website, write a class based on `providers.base.Provider` with
`find_subjects`, `get_papers` and, optionally, `fetch_pdf` and `url_for`, and
add it to `PROVIDERS` in `providers/__init__.py`.

## Building the exe

You need to build on Windows, with Python 3.9 or newer. Use a clean virtual
environment so the exe doesn't include unrelated packages:

```
python -m venv .venv-build
.venv-build\Scripts\Activate.ps1
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --name IGCSE-Downloader main.py
```

The result is `dist\IGCSE-Downloader.exe`. Keep it as a console program (don't
use `--noconsole`), because everything runs through prompts.

If something doesn't work, these options usually help:

| Problem | Add to the `pyinstaller` command |
|---|---|
| The `fontTools` warning appears in the exe | `--collect-submodules fontTools` |
| "Couldn't find a tree builder with the features you requested: lxml" | `--collect-all lxml` |
| Slow start, or antivirus flags the single-file exe | use `--onedir` instead of `--onefile`, then zip the `dist\IGCSE-Downloader` folder |

Before sharing the exe:

- Run it from a different folder than the project, with and without a
  `settings.txt`, to check that the settings file and the downloads folder end
  up next to the exe.
- Don't bundle `settings.txt` or a password into the exe (don't use
  `--add-data` for them). Anyone who runs it gets their own `settings.txt`.
- Don't commit `dist\` or `build\`. Attach the exe to a GitHub Release instead.

## Troubleshooting

- **"no subject matches"**: the code or name doesn't match any subject on that
  website. Try a name instead, another website, or add the code to
  `EDEXCEL_CODES` if it's an Edexcel subject.
- **"No website had papers for ..."**: with `auto`, none of the websites had the
  subject for those years. The message lists what went wrong on each one.
- **"is still locked - is the password correct"**: the dynamicpapers.com password
  is wrong and the site's current one couldn't be fetched. Check the `password`
  line in `settings.txt` and the `DYNAMICPAPERS_PASSWORD` variable (the
  variable wins if both are set), or choose another website.
- **"... file(s) could not be downloaded"**: some files failed on every website
  that has them. Run the program again later to retry just those, or pick
  another website.
- **"settings.txt is not formatted correctly" or similar**: the file must start
  with a `[settings]` line and use `name = value` lines. Delete the file to get
  a fresh one on the next run.
- **"No papers found ... see debug_page.html"**: the site's page layout is not
  what the script expects. The page it saw is saved as `debug_page.html` next to
  the program, which helps when reporting or fixing the problem. Choosing
  another website usually works in the meantime.
- **"Could not strip blank pages"**: the PDF is kept as downloaded, only the
  blank-page cleanup was skipped.
- **"fontTools is required ... but is not installed"**: install it with
  `pip install fonttools` (it is in `requirements.txt`). The program still
  works without it, but a few blank pages may be missed. In an exe built
  without it, rebuild with `--collect-submodules fontTools`.
- **Windows says "Windows protected your PC"**: the exe isn't code signed. Click
  "More info", then "Run anyway", or build it yourself from source.

## Disclaimer

The past papers belong to their exam boards and are hosted by dynamicpapers.com,
PapaCambridge and XtremePapers. This tool is meant for personal study use only.
Please be considerate and don't hammer these sites with repeated large
downloads.

## License

MIT, see [LICENSE](LICENSE).
