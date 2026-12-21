"""Local server for the nollis site and its market-test pages.

Serves the site/ folder (landing page at /, test pages at /test/...), saves
feedback posted to /feedback in data/feedback.jsonl, and shows the answers at
/results (this computer only). Published test pages save to a Google Sheet
instead; this server is for trying things out locally.
Usage: python3 market-tests/server.py [port]
"""
import csv
import html
import io
import json
import os
import re
import secrets
import sys
import threading
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(HERE), 'site')
DATA = os.path.join(HERE, 'data')
LOG = os.path.join(DATA, 'feedback.jsonl')
WAITLIST = os.path.join(DATA, 'waitlist.jsonl')
PAGES = {'scalp-balance': 'Scalp balance', 'conditioner': 'Conditioner'}
# never served to browsers, whatever ends up in site/
HIDDEN = ('data', 'server.py', '__pycache__')
MAX_BODY = 4096
MAX_COMMENT = 500
ID_RE = re.compile(r'^[0-9a-f]{16}$')
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
MAX_EMAIL = 254
MAX_NAME = 60
lock = threading.Lock()


def upsert(rid, page, choice, comment, sent):
    """Create or update one response; a tester's answer is saved as soon as
    it is picked, then updated when they add a comment or press send."""
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with lock:
        os.makedirs(DATA, exist_ok=True)
        rows = load_rows()
        row = next((r for r in rows if r.get('id') == rid), None) if rid else None
        if row is None:
            row = {'id': rid or secrets.token_hex(8), 'page': page, 'time': now, 'sent': False}
            rows.append(row)
        row.update(choice=choice, comment=comment, updated=now)
        row['sent'] = row['sent'] or sent
        tmp = LOG + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        os.replace(tmp, LOG)
        return row['id']


def add_waitlist(email, name, page):
    """Add an email to the launch waitlist. Kept apart from the answers so
    feedback stays anonymous; one row per email address."""
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with lock:
        os.makedirs(DATA, exist_ok=True)
        rows = load_waitlist()
        row = next((r for r in rows if r['email'].lower() == email.lower()), None)
        if row is None:
            rows.append({'email': email, 'name': name, 'page': page, 'time': now})
        elif name:
            row['name'] = name
        tmp = WAITLIST + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        os.replace(tmp, WAITLIST)


def load_waitlist():
    rows = []
    if os.path.exists(WAITLIST):
        with open(WAITLIST, encoding='utf-8') as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def load_rows():
    rows = []
    if os.path.exists(LOG):
        with open(LOG, encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    rows.append(json.loads(line))
    for r in rows:
        r.setdefault('page', 'scalp-balance')  # answers saved before there were two pages
    return rows


def local_time(iso):
    return datetime.fromisoformat(iso).astimezone()


def pct(n, total):
    return round(100 * n / total) if total else 0


def results_page(show, page):
    rows = sorted(load_rows(), key=lambda r: r['time'], reverse=True)
    if page in PAGES:
        rows = [r for r in rows if r['page'] == page]
    total = len(rows)
    yes = sum(r['choice'] == 'yes' for r in rows)
    no = total - yes
    sent = sum(bool(r.get('sent')) for r in rows)
    commented = sum(bool(r.get('comment')) for r in rows)
    tz = datetime.now().astimezone().tzname()

    days = {}
    for r in rows:
        day = local_time(r['time']).date()
        counts = days.setdefault(day, [0, 0])
        counts[0 if r['choice'] == 'yes' else 1] += 1
    day_rows = ''.join(
        '<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>'.format(
            day.strftime('%d %b %Y'), y, n, y + n)
        for day, (y, n) in sorted(days.items(), reverse=True))
    if not day_rows:
        day_rows = '<tr><td colspan="4" class="res-empty">No responses yet.</td></tr>'

    shown = [r for r in rows if r['choice'] == show] if show in ('yes', 'no') else rows
    resp_rows = ''
    for r in shown:
        when = local_time(r['time'])
        updated = local_time(r['updated']) if r.get('updated') else when
        edited = ''
        if abs((updated - when).total_seconds()) >= 60:
            edited = '<span class="res-edit">comment added {}</span>'.format(updated.strftime('%d %b, %H:%M'))
        resp_rows += (
            '<tr><td class="res-when">{date}<br><span>{clock}</span></td><td>{product}</td>'
            '<td><span class="res-tag res-{c}">{label}</span></td>'
            '<td>{status}</td><td class="res-text">{text}{edited}</td></tr>'
        ).format(
            date=when.strftime('%d %b %Y'),
            clock=when.strftime('%H:%M'),
            product=html.escape(PAGES.get(r['page'], r['page'])),
            c=r['choice'],
            label='Would buy' if r['choice'] == 'yes' else 'Would not buy',
            status='Sent' if r.get('sent') else 'Answer only',
            text=html.escape(r['comment']) if r.get('comment') else '<span class="res-none">&mdash;</span>',
            edited=edited)
    if not resp_rows:
        resp_rows = '<tr><td colspan="5" class="res-empty">No responses here yet.</td></tr>'

    def link(new_show, new_page):
        query = {}
        if new_show != 'all':
            query['show'] = new_show
        if new_page != 'all':
            query['page'] = new_page
        return '/results' + ('?' + urlencode(query) if query else '')

    def tab(key, label):
        cls = ' class="res-on"' if show == key else ''
        return '<a href="{}"{}>{}</a>'.format(link(key, page), cls, label)

    def product_tab(key, label):
        cls = ' class="res-on"' if page == key else ''
        return '<a href="{}"{}>{}</a>'.format(link(show, key), cls, label)

    product_tabs = product_tab('all', 'All products') + ''.join(product_tab(k, v) for k, v in PAGES.items())

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="30">
<title>nollis — feedback results</title>
<link rel="stylesheet" href="/css/base.css">
<style>
  body {{ background: var(--cream); color: var(--ink); }}
  .res {{ padding-top: 64px; padding-bottom: 96px; }}
  .res h1 {{ margin-bottom: 8px; }}
  .res-products {{ margin-bottom: 20px; }}
  .res-sub {{ color: var(--ink-muted); margin-bottom: 40px; }}
  .res-stats {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 24px; }}
  .res-stat {{ background: var(--cream); border: 1px solid rgba(92,111,148,0.18); border-radius: 10px; padding: 24px; min-width: 0; }}
  .res-num {{ font-family: var(--font-display); font-size: 40px; font-weight: 700; color: var(--navy); line-height: 1.1; }}
  .res-label {{ color: var(--ink-muted); font-size: 14px; margin-top: 6px; }}
  .res-bar {{ display: flex; height: 16px; border-radius: 8px; overflow: hidden; background: rgba(92,111,148,0.15); margin-bottom: 8px; }}
  .res-bar span {{ display: block; }}
  .res-bar .y {{ background: var(--navy); }}
  .res-bar .n {{ background: rgba(92,111,148,0.45); }}
  .res-legend {{ display: flex; gap: 24px; font-size: 14px; color: var(--ink-muted); margin-bottom: 8px; }}
  .res-legend .k::before {{ content: ''; display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 8px; }}
  .res-legend .y::before {{ background: var(--navy); }}
  .res-legend .n::before {{ background: rgba(92,111,148,0.45); }}
  .res-note {{ font-size: 14px; color: var(--ink-muted); margin-bottom: 48px; }}
  .res-head {{ display: flex; align-items: baseline; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }}
  .res-head h2 {{ font-size: 24px; }}
  .res-section {{ margin-bottom: 48px; }}
  .res-tabs {{ display: flex; gap: 8px; font-size: 14px; flex-wrap: wrap; }}
  .res-tabs a {{ padding: 8px 14px; border-radius: 6px; border: 1.5px solid rgba(92,111,148,0.32); color: var(--ink); }}
  .res-tabs a.res-on {{ border-color: var(--navy); background: rgba(92,111,148,0.18); font-weight: 700; }}
  .res-scroll {{ background: var(--cream); border: 1px solid rgba(92,111,148,0.18); border-radius: 10px; overflow-x: auto; }}
  .res-table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  .res-table th {{ text-align: left; font-weight: 700; color: var(--ink-muted); padding: 14px 20px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
  .res-table td {{ padding: 14px 20px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  .res-table tr:last-child td {{ border-bottom: 0; }}
  .res-table td:first-child {{ white-space: nowrap; }}
  .res-when {{ white-space: nowrap; }}
  .res-when span {{ color: var(--ink-muted); }}
  .res-text {{ min-width: 220px; line-height: 1.6; overflow-wrap: anywhere; }}
  .res-edit {{ display: block; font-size: 13px; color: var(--ink-muted); margin-top: 4px; }}
  .res-none {{ color: var(--ink-muted); }}
  .res-tag {{ font-size: 13px; padding: 4px 10px; border-radius: 4px; background: rgba(92,111,148,0.18); white-space: nowrap; }}
  .res-tag.res-yes {{ background: var(--navy); color: #fff; }}
  .res-empty {{ color: var(--ink-muted); text-align: center; }}
  .res-export {{ display: inline-block; font-size: 14px; color: var(--navy); text-decoration: underline; text-underline-offset: 3px; }}
  @media (max-width: 700px) {{ .res-stats {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .res {{ padding-top: 40px; padding-bottom: 64px; }} }}
</style>
</head>
<body>
<main class="wrap res">
  <h1>Feedback results</h1>
  <nav class="res-tabs res-products" aria-label="Filter by product">{product_tabs}</nav>
  <p class="res-sub">Local view only. Times are in your computer's time zone ({html.escape(tz)}). This page refreshes every 30 seconds.</p>
  <div class="res-stats">
    <div class="res-stat"><div class="res-num">{total}</div><div class="res-label">Responses</div></div>
    <div class="res-stat"><div class="res-num">{yes}</div><div class="res-label">Would buy ({pct(yes, total)}%)</div></div>
    <div class="res-stat"><div class="res-num">{no}</div><div class="res-label">Would not buy ({pct(no, total)}%)</div></div>
    <div class="res-stat"><div class="res-num">{commented}</div><div class="res-label">With a comment</div></div>
  </div>
  <div class="res-bar" role="img" aria-label="{pct(yes, total)}% would buy, {pct(no, total)}% would not buy"><span class="y" style="width:{pct(yes, total)}%"></span><span class="n" style="width:{pct(no, total)}%"></span></div>
  <div class="res-legend"><span class="k y">Would buy</span><span class="k n">Would not buy</span></div>
  <p class="res-note">{total - sent} of {total} picked an answer without pressing Send feedback. They are counted here.</p>

  <section class="res-section">
    <div class="res-head"><h2>By day</h2></div>
    <div class="res-scroll"><table class="res-table">
      <thead><tr><th>Date</th><th>Would buy</th><th>Would not buy</th><th>Total</th></tr></thead>
      <tbody>{day_rows}</tbody>
    </table></div>
  </section>

  <section class="res-section">
    <div class="res-head">
      <h2>All responses</h2>
      <nav class="res-tabs" aria-label="Filter responses">{tab('all', 'All')}{tab('yes', 'Would buy')}{tab('no', 'Would not buy')}</nav>
    </div>
    <div class="res-scroll"><table class="res-table">
      <thead><tr><th>Date and time</th><th>Product</th><th>Answer</th><th>Status</th><th>Comment</th></tr></thead>
      <tbody>{resp_rows}</tbody>
    </table></div>
  </section>
  <a class="res-export" href="/results.csv">Download all responses (CSV)</a>
  <a class="res-export" href="/waitlist.csv">Download waitlist (CSV), {len(load_waitlist())} signed up</a>
</main>
</body>
</html>"""


def csv_safe(value):
    # stop spreadsheet apps from running a comment as a formula
    return "'" + value if value[:1] in ('=', '+', '-', '@', '\t', '\r') else value


def waitlist_csv():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(['date', 'time', 'email', 'first name', 'product page'])
    for r in sorted(load_waitlist(), key=lambda r: r['time']):
        when = local_time(r['time'])
        w.writerow([when.strftime('%Y-%m-%d'), when.strftime('%H:%M'), csv_safe(r['email']),
                    csv_safe(r.get('name', '')), r.get('page', '')])
    return out.getvalue()


def results_csv():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(['date', 'time', 'product', 'answer', 'finished', 'comment'])
    for r in sorted(load_rows(), key=lambda r: r['time']):
        when = local_time(r['time'])
        w.writerow([when.strftime('%Y-%m-%d'), when.strftime('%H:%M'), r['page'], r['choice'],
                    'yes' if r.get('sent') else 'no', csv_safe(r.get('comment', ''))])
    return out.getvalue()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def do_POST(self):
        if self.path != '/feedback':
            self.send_error(404)
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            if length <= 0 or length > MAX_BODY:
                raise ValueError('bad length')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError('bad body')
            if data.get('type') == 'waitlist':
                email = data.get('email')
                name = data.get('name', '')
                if (not isinstance(email, str) or not isinstance(name, str)
                        or data.get('page') not in PAGES):
                    raise ValueError('bad fields')
                email = email.strip()
                if len(email) > MAX_EMAIL or not EMAIL_RE.match(email):
                    raise ValueError('bad email')
                add_waitlist(email, name.strip()[:MAX_NAME], data['page'])
                self.send_body('{"ok": true}', 'application/json')
                return
            choice = data.get('choice')
            comment = data.get('comment', '')
            if choice not in ('yes', 'no') or not isinstance(comment, str):
                raise ValueError('bad fields')
            page = data.get('page')
            if page not in PAGES:
                raise ValueError('bad page')
            rid = data.get('id')
            if not isinstance(rid, str) or not ID_RE.match(rid):
                rid = None
        except (ValueError, json.JSONDecodeError):
            self.send_error(400)
            return
        rid = upsert(rid, page, choice, comment.strip()[:MAX_COMMENT], data.get('sent') is True)
        body = json.dumps({'id': rid}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # always re-check with the server, so edits show up without a hard refresh
        if not getattr(self, 'sent_cache_header', False):
            self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def send_body(self, body, content_type):
        data = body.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.sent_cache_header = True
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path in ('/results', '/results.csv', '/waitlist.csv'):
            # results are for the site owner: only from this computer
            if self.client_address[0] not in ('127.0.0.1', '::1'):
                self.send_error(404)
                return
            if parts.path == '/results':
                query = parse_qs(parts.query)
                show = query.get('show', ['all'])[0]
                page = query.get('page', ['all'])[0]
                self.send_body(results_page(show, page), 'text/html; charset=utf-8')
            elif parts.path == '/waitlist.csv':
                self.send_body(waitlist_csv(), 'text/csv; charset=utf-8')
            else:
                self.send_body(results_csv(), 'text/csv; charset=utf-8')
            return
        rel = os.path.relpath(self.translate_path(self.path), ROOT)
        names = rel.split(os.sep)
        if rel.startswith('..') or any((n.startswith('.') and n != '.') or n in HIDDEN or n.startswith('feedback.jsonl') for n in names):
            self.send_error(404)
            return
        super().do_GET()

    def list_directory(self, path):
        self.send_error(404)  # no folder listings

    do_HEAD = do_GET


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8814
    ThreadingHTTPServer(('', port), Handler).serve_forever()
