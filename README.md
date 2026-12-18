# nollis-site

Marketing pages for nollis. Plain HTML and CSS, no build step.

## Layout

```
site/                           everything that goes live (GitHub Pages)
  index.html                    landing page: links to both products
  scalp-balance/index.html      scalp treatment page
  conditioner/index.html        leave-in conditioner page
  css/base.css                  shared styles
  assets/
    shared/                     images used by more than one page
    scalp-balance/              images for the scalp treatment page
    conditioner/                images for the conditioner page
    landing/                    images only the landing page uses
    _unused/                    old photos nothing links to any more

market-tests/                   not published; standalone test pages
  scalp-balance/index.html      no price, "would you buy it?" form
  conditioner/index.html        same, for the conditioner
  feedback.css, feedback.js     shared by both test pages
  server.py                     saves answers, shows /results (this computer only)
  data/                         feedback.jsonl lives here (git-ignored)
```

Pages use relative paths (`../css/base.css`), because GitHub Pages serves this
repo under `/nollis-site/`.

## Run locally

Live pages (landing at `/`):

```
python3 -m http.server 8811 --directory site
```

Market tests, results and the feedback form:

```
python3 market-tests/server.py 8814
```

- http://localhost:8814/market-tests/scalp-balance/
- http://localhost:8814/market-tests/conditioner/
- http://localhost:8814/results (only opens from this computer)

## Keeping the test pages in step

Each test page is a copy of its live page with the price and buy buttons
removed and the feedback section added. If you change a live page, make the
same change in its test page.
