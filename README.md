# nollis-site

Marketing pages for nollis. Plain HTML and CSS, no build step.

## Layout

```
site/                           everything that goes live (GitHub Pages)
  index.html                    landing page: links to both products
  scalp-balance/index.html      scalp treatment page
  conditioner/index.html        leave-in conditioner page
  test/                         standalone market-test pages (not linked anywhere)
    scalp-balance/index.html    no price, "would you buy it?" form
    conditioner/index.html      same, for the conditioner
    feedback.js, feedback.css   shared by both test pages
    config.js                   web app address of the Google Sheet that saves answers
  css/base.css                  shared styles
  assets/
    shared/                     images used by more than one page
    scalp-balance/              images for the scalp treatment page
    conditioner/                images for the conditioner page
    landing/                    images only the landing page uses
    _unused/                    old photos nothing links to any more

market-tests/                   not published
  server.py                     local server: saves answers, shows /results (this computer only)
  data/                         feedback.jsonl lives here (git-ignored)
  google-sheet/                 Code.gs and the setup steps for saving published answers
```

Pages use relative paths (`../css/base.css`), because GitHub Pages serves this
repo under `/nollis-site/`.

## Run locally

```
python3 market-tests/server.py 8814
```

- http://localhost:8814/ landing page
- http://localhost:8814/test/scalp-balance/
- http://localhost:8814/test/conditioner/
- http://localhost:8814/results (only opens from this computer)

Run this way, test answers are saved in `market-tests/data/feedback.jsonl` and
waitlist sign-ups in `market-tests/data/waitlist.jsonl` (download it at
http://localhost:8814/waitlist.csv).

## Published test pages

After a push to `main` the workflow publishes `site/`, so the test pages are at
`/nollis-site/test/scalp-balance/` and `/nollis-site/test/conditioner/`. They are
not linked from the landing page and ask search engines to skip them, but they
are public. Published pages save answers to a Google Sheet: follow
`market-tests/google-sheet/README.md` once and paste the address into
`site/test/config.js`.

## Keeping the test pages in step

Each test page is a copy of its live page with the price and buy buttons
removed and the feedback section added. If you change a live page, make the
same change in its test page.
