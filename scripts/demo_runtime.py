"""Bounded owned-fixture runtime; does not claim full REA or equivalence."""
import hashlib
import importlib.util
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError

from observation_understanding import build_understanding_from_observation

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / 'investigations/owned-form-demo'


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    return path


def ref(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.forms, self.fields, self.text = [], [], []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.forms.append(attrs)
        if tag in ('input', 'textarea', 'select'):
            self.fields.append(attrs)

    def handle_data(self, data):
        self.text.append(data.strip())


def capture(url, fields=None):
    data = None if fields is None else urlencode(fields).encode()
    try:
        response = urlopen(url, data=data, timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        html = response.read().decode()
        page = Page(html)
        return {'method': 'GET' if data is None else 'POST', 'status': response.code,
                'submitted_fields': fields, 'html': html, 'forms': page.forms,
                'fields': page.fields, 'text': page.text}


def observe(url, initial):
    return {'method': 'HTTP response and HTML capture (not browser rendering)',
            'scope': 'owned loopback fixture only', 'initial': initial,
            'accepted': capture(url, {'issue': 'Leaking tap'}),
            'rejected': capture(url, {'issue': ''}),
            'residuals': ['Browser rendering not verified', 'Persistence and delivery not observed',
                          'No upstream REA execution or independent reconstruction']}


def browser_adapter(url):
    """Execute the existing catalog's Playwright provider, without installation."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'tool_id': 'playwright', 'result': 'BLOCKED', 'missing_dependency': 'Python playwright', 'purpose': 'owned fixture browser scenario'}
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:
            message = str(exc)
            return {'tool_id': 'playwright', 'result': 'BLOCKED' if 'Executable doesn\'t exist' in message else 'FAIL',
                    'missing_dependency': 'Playwright Chromium browser executable' if 'Executable doesn\'t exist' in message else None,
                    'error': message.splitlines()[0], 'purpose': 'owned fixture browser scenario'}
        try:
            page = browser.new_page()
            page.goto(url)
            page.locator('[name=issue]').fill('Browser test')
            page.get_by_role('button', name='Submit request').click()
            actual = page.locator('[role=status]').inner_text()
            return {'tool_id': 'playwright', 'result': 'PASS' if actual == 'Request submitted: Browser test' else 'FAIL',
                    'actual': actual, 'purpose': 'owned fixture browser scenario'}
        finally:
            browser.close()


def run():
    spec = importlib.util.spec_from_file_location('owned_fixture', CASE / 'fixture.py')
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    server = fixture.server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = 'http://127.0.0.1:' + str(server.server_port) + '/'
    try:
        initial = capture(url)
        with ThreadPoolExecutor(max_workers=3) as pool:
            observation = pool.submit(observe, url, initial)
            early = pool.submit(build_understanding_from_observation, {'initial': initial})
            adapter = pool.submit(browser_adapter, url)
            findings = observation.result()
            initial_understanding = early.result()
            receipt = adapter.result()
        obs_path = write(CASE / 'evidence/observation.json', findings)
        understanding = build_understanding_from_observation(json.loads(obs_path.read_text()), initial_understanding)
        pu_path = write(CASE / 'product_understanding.json', understanding)
        receipt['observation'] = ref(obs_path)
        receipt_path = write(CASE / 'receipts/playwright.json', receipt)
        checks = {'initial_form': bool(initial['forms']), 'accepted': findings['accepted']['status'] == 200 and 'Request submitted: Leaking tap' in findings['accepted']['text'],
                  'rejected': findings['rejected']['status'] == 400 and 'Issue is required' in findings['rejected']['text']}
        kit = {'target_slug': CASE.name, 'observation': ref(obs_path), 'product_understanding': ref(pu_path),
               'receipts': [ref(receipt_path)], 'http_checks': checks, 'browser_result': receipt['result'],
               'residual_unknowns': findings['residuals'], 'functional_equivalence_certified': False,
               'review_gate': 'human_required_before_build_phase'}
        write(CASE / 'rebuild_kit.json', kit)
        print(json.dumps(kit, indent=2))
        return 0 if all(checks.values()) and receipt['result'] != 'FAIL' else 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == '__main__':
    raise SystemExit(run())
