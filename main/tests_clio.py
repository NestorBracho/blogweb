"""Clio's chat widget (static/js/clio.js) in a real browser, against a stand-in for Clio's API.

Playwright answers the requests to CLIO_URL itself, so no test reaches the real Clio; the Content-Security-Policy
still sees them go to Clio's address. Without Playwright's Chromium (`playwright install chromium`) the tests are
skipped, unless REQUIRE_BROWSER_TESTS is set, as in the CI, where a missing browser fails them instead.
"""

import json
import os
import unittest

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase

from config.testing import reverse_in

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

API_URL = f'{settings.CLIO_URL}/api/chat/'
CORS = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'content-type',
    'Access-Control-Allow-Methods': 'OPTIONS, POST',
    'Access-Control-Expose-Headers': 'retry-after',
}
CONVERSATION = '6f1c2b8e-3a5d-4e7f-9b0a-1c2d3e4f5a6b'


def answer(text, reason='answered', sources=(), conversation_id=CONVERSATION):
    return {'conversation_id': conversation_id, 'answer': text, 'reason': reason, 'sources': list(sources)}


class FakeClio:
    """Answers the widget's requests in order with the replies queued, and keeps what it was sent."""

    def __init__(self):
        self.requests = []
        self.replies = []

    def reply(self, body, status=200, headers=None):
        self.replies.append((status, body, headers or {}))

    def handle(self, route):
        if route.request.method == 'OPTIONS':
            route.fulfill(status=200, headers=CORS)
            return
        self.requests.append(json.loads(route.request.post_data))
        status, body, headers = self.replies.pop(0) if self.replies else (200, answer('Hello.'), {})
        route.fulfill(
            status=status, headers={**CORS, **headers}, content_type='application/json', body=json.dumps(body)
        )


class ClioInTheBrowserTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        # Playwright's sync API runs an event loop in this thread, where Django otherwise refuses database calls
        os.environ.setdefault('DJANGO_ALLOW_ASYNC_UNSAFE', 'true')
        required = bool(os.environ.get('REQUIRE_BROWSER_TESTS'))
        if sync_playwright is None:  # pragma: no cover
            if required:
                raise RuntimeError('REQUIRE_BROWSER_TESTS is set but Playwright is not installed')
            raise unittest.SkipTest('Playwright is not installed')
        cls.playwright = sync_playwright().start()
        try:
            cls.browser = cls.playwright.chromium.launch()
        except PlaywrightError as error:  # pragma: no cover
            cls.playwright.stop()
            if required:
                raise
            raise unittest.SkipTest('No browser for Playwright: run `playwright install chromium`') from error
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.clio = FakeClio()
        self.page.route(API_URL, self.clio.handle)

    def tearDown(self):
        self.context.close()

    def visit(self, path):
        self.page.goto(self.live_server_url + path)

    def open_chat(self):
        self.page.locator('.clio__launcher').click()
        expect(self.page.locator('.clio__panel')).to_be_visible()

    def ask(self, question):
        self.page.locator('.clio__input').fill(question)
        self.page.locator('.clio__input').press('Enter')

    def last_answer(self):
        return self.page.locator('.clio__log > .clio__message').last

    def wait_for_answer(self, count=1):
        expect(self.page.locator('.clio__message--clio:not(.clio__message--welcome)')).to_have_count(count)

    def test_answers_and_tells_clio_the_page_being_read(self):
        self.clio.reply(answer('It used Django and SQLite.'))
        self.visit(reverse_in('en', 'main:case-detail', slug='this-site'))
        self.open_chat()

        self.ask('  What stack did it use?  ')

        expect(self.last_answer()).to_have_text('It used Django and SQLite.')
        self.assertEqual(
            self.clio.requests,
            [
                {
                    'message': 'What stack did it use?',
                    'page_language': 'en',
                    'conversation_id': None,
                    'page_path': '/en/cases/this-site/',
                    'page_title': 'This site',
                }
            ],
        )

    def test_speaks_the_language_of_the_page(self):
        self.visit(reverse_in('es', 'main:index'))

        expect(self.page.locator('.clio__launcher')).to_contain_text('Pregúntale a Clío')
        self.open_chat()
        self.ask('¿Qué hace Nestor?')
        self.wait_for_answer()

        self.assertEqual(self.clio.requests[0]['page_language'], 'es')

    def test_carries_the_conversation_from_page_to_page(self):
        self.clio.reply(answer('First answer.'))
        self.clio.reply(answer('Second answer.', conversation_id='11111111-2222-3333-4444-555555555555'))
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('First question')
        self.wait_for_answer()

        self.visit(reverse_in('en', 'main:cv'))

        # Still open, with what was said
        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.page.locator('.clio__log')).to_contain_text('First answer.')
        self.ask('Second question')
        self.wait_for_answer(2)
        self.assertEqual(self.clio.requests[1]['conversation_id'], CONVERSATION)
        self.assertEqual(self.clio.requests[1]['page_path'], '/en/cv/')

        # Clio's last id is the one that counts
        self.ask('Third question')
        self.wait_for_answer(3)
        self.assertEqual(self.clio.requests[2]['conversation_id'], '11111111-2222-3333-4444-555555555555')

    def test_new_chat_starts_over(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hello')
        self.wait_for_answer()

        self.page.locator('[data-clio-reset]').click()
        self.ask('Hello again')
        self.wait_for_answer()

        self.assertIsNone(self.clio.requests[1]['conversation_id'])

    def test_never_runs_html_from_clio_and_only_links_this_site(self):
        self.clio.reply(
            answer(
                '<img src="x" onerror="window.hacked = true"> **Django** and `SQLite`. '
                'See [the CV](/en/cv/), [this](https://evil.example/x), https://evil.example/y or /en/contact/.'
            )
        )
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()

        message = self.last_answer()
        expect(message.locator('img')).to_have_count(0)
        self.assertIsNone(self.page.evaluate('window.hacked'))
        expect(message.locator('strong')).to_have_text('Django')
        expect(message.locator('code')).to_have_text('SQLite')
        hrefs = message.locator('a').evaluate_all('links => links.map(link => link.getAttribute("href"))')
        self.assertEqual(hrefs, ['/en/cv/', '/en/contact/'])
        expect(message).to_contain_text('https://evil.example/y')

    def test_lists_each_source_once_and_marks_another_language(self):
        sources = [
            {'id': 'a', 'title': 'EN › Professional experience', 'url': '/en/cv/'},
            {'id': 'b', 'title': 'Caso 7 · Este sitio › ES', 'url': '/es/cases/this-site/'},
            {'id': 'c', 'title': 'No page', 'url': None},
            {'id': 'd', 'title': 'Again', 'url': '/en/cv/'},
            {'id': 'e', 'title': 'Elsewhere', 'url': 'https://evil.example/'},
        ]
        self.clio.reply(answer('Here.', sources=sources))
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()

        links = self.last_answer().locator('.clio__sources a')
        expect(links).to_have_text(['Professional experience', 'Caso 7 · Este sitio (ES)'])
        expect(links.last).to_have_attribute('hreflang', 'es')

    def test_waits_as_long_as_clio_asks_after_too_many_messages(self):
        self.clio.reply(
            answer('You have sent many messages. Try again soon.', reason='rate_limited'),
            status=429,
            headers={'Retry-After': '1'},
        )
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        self.ask('Hi')

        expect(self.last_answer()).to_have_text('You have sent many messages. Try again soon.')
        expect(self.page.locator('.clio__send')).to_be_disabled()
        expect(self.page.locator('.clio__status')).to_have_text('You can write again in a few minutes.')
        expect(self.page.locator('.clio__send')).to_be_enabled(timeout=4000)

    def test_shows_the_monthly_limit_as_an_answer(self):
        self.clio.reply(answer('Clio is resting until next month: /en/contact/', reason='budget_reached'))
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()

        expect(self.last_answer().locator('a')).to_have_attribute('href', '/en/contact/')
        expect(self.page.locator('.clio__send')).to_be_enabled()

    def test_fails_quietly_and_leaves_the_contact_form(self):
        self.clio.reply({'detail': 'Clio is unavailable right now. Please try again later.'}, status=503)
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        self.ask('Hi')

        error = self.page.locator('.clio__message--error')
        expect(error).to_contain_text('Clio can’t answer right now.')
        expect(error.locator('a')).to_have_attribute('href', reverse_in('en', 'main:contact'))
        expect(self.page.locator('.clio__send')).to_be_enabled()

    def test_turns_the_field_off_when_clio_is_off(self):
        self.clio.reply(answer('Clio is off right now.', reason='disabled'))
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        self.ask('Hi')

        expect(self.last_answer()).to_have_text('Clio is off right now.')
        expect(self.page.locator('.clio__input')).to_be_disabled()
        expect(self.page.locator('.clio__status')).to_have_text('Clio is off for now.')

    def test_suggestions_start_the_conversation(self):
        self.visit(reverse_in('en', 'main:case-detail', slug='this-site'))
        self.open_chat()

        self.page.get_by_role('button', name='What stack did this case use?').click()
        self.wait_for_answer()

        self.assertEqual(self.clio.requests[0]['message'], 'What stack did this case use?')
        expect(self.page.locator('.clio__suggestions')).to_be_hidden()

    def test_leaves_out_a_page_path_clio_would_reject(self):
        # Capitals break Clio's rule for the path; the 404 page still has the widget
        self.visit('/en/No_Such_Page/')
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()

        self.assertNotIn('page_path', self.clio.requests[0])

    def test_escape_closes_the_panel_and_gives_focus_back(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        expect(self.page.locator('.clio__input')).to_be_focused()

        self.page.keyboard.press('Escape')

        expect(self.page.locator('.clio__panel')).to_be_hidden()
        expect(self.page.locator('.clio__launcher')).to_be_focused()
        expect(self.page.locator('.clio__launcher')).to_have_attribute('aria-expanded', 'false')

    def test_takes_the_whole_screen_on_a_phone(self):
        self.page.set_viewport_size({'width': 375, 'height': 812})
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        box = self.page.locator('.clio__panel').bounding_box()

        self.assertEqual((box['x'], box['y'], box['width'], box['height']), (0, 0, 375, 812))
