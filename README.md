# Windows Diagnostics Toolkit website

This repository contains the standalone static website for [Windows Diagnostics Toolkit (WDT)](https://github.com/0x0bug/windows-diagnostics-toolkit).

Production: [https://wdt.digital/](https://wdt.digital/)

## Bootstrap ownership

The canonical bootstrap is [`scripts/bootstrap/run.ps1`](https://github.com/0x0bug/windows-diagnostics-toolkit/blob/main/scripts/bootstrap/run.ps1) in the main WDT repository. This website publishes a copy as `run.ps1`.

Do not edit `run.ps1` manually. Synchronize it from the canonical WDT bootstrap. The Pages deployment gate compares the two files byte for byte and prevents publication when their SHA-256 hashes differ.

## Repository structure

- Public HTML is discovered recursively; service, test, build, fixture, asset, and hidden directories are excluded.
- `assets/` contains the dependency-free CSS, JavaScript, and images.
- `cases/` contains the case index and diagnostic articles.
- `tests/` contains static site, artifact, bootstrap, and production smoke tests.
- `.github/workflows/` contains validation, drift monitoring, production monitoring, and Pages deployment workflows.
- `run.ps1` is the published copy of the canonical WDT bootstrap.

## Website languages

The English site remains the default. Russian, German, Spanish, French, Brazilian
Portuguese, Simplified Chinese and Japanese each have a translated landing page,
download page, troubleshooting index and support-report guide. Other technical
articles, the interactive demonstration and actual toolkit output remain English;
localized pages label those links accordingly. Every translated page has a
self-canonical and reciprocal `hreflang` including `x-default` for English.

Translation copy lives in `scripts/locales/*.txt`. The standard-library-only
development helper renders committed static HTML; it is not run by the deployed
site and adds no dependency to the toolkit. After updating copy or the published
release URLs/checksum on the English homepage, regenerate and verify the pages:

```console
python3 scripts/Generate-LocalizedSite.py
python3 scripts/Generate-LocalizedSite.py --check
```

The generated pages are discovered by the existing sitemap and artifact pipeline.
Do not add alternates for articles that are not translated.

## Local checks

Run the dependency-free static checks with PowerShell:

```powershell
pwsh -NoProfile -File ./tests/sitemap.tests.ps1
pwsh -NoProfile -File ./tests/site-seo.tests.ps1
pwsh -NoProfile -File ./tests/site-assets.tests.ps1
```

`sitemap.xml` is a generated deployment artifact and is not committed. Sitemap tests generate it twice in a temporary location, validate its full contents, and verify byte-for-byte idempotency. Pages artifact preparation generates the production file directly from the checked-out Git history, so squash merges cannot leave a stale source copy behind.

The Pages workflow runs the production smoke test as a dependent job after each
successful deployment from `main`. The separate production monitor retains its
daily schedule and manual dispatch. Both check HTTPS availability, public metadata
and exact production bootstrap bytes against WDT `main`. Update release links,
the ZIP checksum and the synchronized bootstrap only after the corresponding WDT
release assets have been published.

## Adding an indexable page

Add the HTML file outside service, test, build, fixture, asset, hidden, `internal`, and `dev` directories. The page must:

- use one absolute HTTPS canonical on `wdt.digital` that matches its published path;
- avoid restrictive `noindex`, `nofollow`, or `none` robots directives;
- include the existing title, description, H1, Open Graph, Twitter, icon, navigation, and local-reference conventions;
- have an incoming internal link from another indexable page.

Root `index.html` maps to `https://wdt.digital/`; a directory `index.html` maps to a trailing-slash URL; other HTML filenames remain in the canonical URL. `404.html` and pages with `noindex` are never included in the sitemap.

Every sitemap `lastmod` is the W3C timestamp from the latest Git author commit for its HTML file. New pages therefore need Git history before sitemap validation. Running the generator twice for the same repository state must produce identical bytes; no generated sitemap file is added to the commit.

To preview the site locally:

```console
python -m http.server 8000
```

Then open `http://localhost:8000/`.

## Line endings

PowerShell files are stored and checked out with LF line endings (`.gitattributes`: `*.ps1 text eol=lf`). This keeps the byte-for-byte bootstrap SHA-256 comparison identical on Windows checkouts with `core.autocrlf=true`.

## License

The website source is available under the [MIT License](LICENSE).
