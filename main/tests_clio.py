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
from django.test import override_settings

from config.testing import reverse_in

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

API_URL = f'{settings.CLIO_URL}/api/chat/'
CATALOG_URL = f'{settings.CLIO_URL}/api/catalog/'
CATALOG = {
    'version': 1,
    'entries': [
        {
            'id': 'example-significant',
            'kind': 'example',
            'significant': True,
            'label': 'An example',
            'phrases': {'es': 'Esto lo dije yo.', 'en': 'I said this.'},
        },
        {
            'id': 'example-quiet',
            'kind': 'example',
            'significant': False,
            'label': 'A quiet example',
            'phrases': {'es': 'Shh.', 'en': 'Hush.'},
        },
    ]
    + [
        {
            'id': f'cycle-{number:02}',
            'kind': 'cycle',
            'significant': True,
            'label': f'Step {number}',
            'phrases': {'es': f'Paso {number}.', 'en': f'Step {number}.'},
        }
        for number in range(1, 26)
    ]
    + [
        # The theme phrases of catalog v2 (FR65)
        {
            'id': 'theme-protest',
            'kind': 'theme',
            'significant': True,
            'label': 'Protest',
            'phrases': {'es': 'Prefiero lo oscuro.', 'en': 'I prefer the dark.'},
        },
        {
            'id': 'theme-give-in',
            'kind': 'theme',
            'significant': False,
            'label': 'Give in',
            'phrases': {'es': 'Bueno, luz.', 'en': 'Fine, light.'},
        },
        {
            'id': 'theme-back-to-dark',
            'kind': 'theme',
            'significant': False,
            'label': 'Back to dark',
            'phrases': {'es': 'Mucho mejor.', 'en': 'Much better.'},
        },
        {
            'id': 'theme-keeps-changing',
            'kind': 'theme',
            'significant': False,
            'label': 'Keeps changing',
            'phrases': {'es': '¿Decidimos?', 'en': 'Make up your mind?'},
        },
        {
            'id': 'theme-system-light',
            'kind': 'theme',
            'significant': False,
            'label': 'System light',
            'phrases': {'es': 'Tu sistema pidió luz.', 'en': 'Your system asked for light.'},
        },
    ]
    + [
        # Entries the widget must leave out on an English page: an id Clio refuses, no English, a blank phrase
        {'id': 'Bad_Id', 'kind': 'example', 'significant': True, 'label': 'Bad', 'phrases': {'en': 'Bad.'}},
        {'id': 'only-es', 'kind': 'example', 'significant': True, 'label': 'ES', 'phrases': {'es': 'Solo.'}},
        {'id': 'blank', 'kind': 'example', 'significant': True, 'label': 'Blank', 'phrases': {'en': '  '}},
    ],
}
ISO_UTC = r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$'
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

        self.catalog = (200, json.dumps(CATALOG))
        self.catalog_requests = 0
        # When set, the catalog requests wait in held until release_catalog()
        self.hold_catalog = False
        self.held = []

    def reply(self, body, status=200, headers=None):
        self.replies.append((status, body, headers or {}))

    def fail(self):
        """The next question gets no answer at all, as when the network is down."""
        self.replies.append(None)

    def handle(self, route):
        if route.request.method == 'OPTIONS':
            route.fulfill(status=200, headers=CORS)
            return
        self.requests.append(json.loads(route.request.post_data))
        reply = self.replies.pop(0) if self.replies else (200, answer('Hello.'), {})
        if reply is None:
            route.abort()
            return
        status, body, headers = reply
        route.fulfill(
            status=status, headers={**CORS, **headers}, content_type='application/json', body=json.dumps(body)
        )

    def handle_catalog(self, route):
        self.catalog_requests += 1
        if self.hold_catalog:
            self.held.append(route)
            return
        status, body = self.catalog
        route.fulfill(status=status, headers=CORS, content_type='application/json', body=body)

    def release_catalog(self):
        self.hold_catalog = False
        status, body = self.catalog
        while self.held:
            self.held.pop(0).fulfill(status=status, headers=CORS, content_type='application/json', body=body)


class ClioBrowserTestCase(StaticLiveServerTestCase):
    """A real browser against FakeClio; the tests are in the classes below."""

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
        self.clio = FakeClio()
        # Playwright's Chromium asks for light by default, and treats no-preference the same; a system that asks for
        # dark gets what one that doesn't say gets, the default dark theme
        self.new_page(color_scheme='dark')

    def new_page(self, **options):
        if getattr(self, 'context', None):
            self.context.close()
        self.context = self.browser.new_context(**options)
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)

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

    def clio_api(self, call, *ids):
        """Calls window.clio.<call> for each id once the catalog is in, and returns the results."""
        return self.page.evaluate(
            'async ([call, ids]) => { await clio.ready; return ids.map(id => clio[call](id)); }', [call, list(ids)]
        )

    def assert_events(self, events, expected):
        self.assertEqual([(event['id'], event['path']) for event in events], expected)
        for event in events:
            self.assertEqual(set(event), {'id', 'path', 'at'})
            self.assertRegex(event['at'], ISO_UTC)


class ClioInTheBrowserTests(ClioBrowserTestCase):
    def test_gives_the_catalogs_phrases_in_the_language_of_the_page(self):
        self.visit(reverse_in('es', 'main:index'))

        self.assertEqual(self.clio_api('phrase', 'example-significant', 'nope'), ['Esto lo dije yo.', None])
        self.assertEqual(self.clio_api('ids', 'cycle-0'), [[f'cycle-0{number}' for number in range(1, 10)]])
        self.assertEqual(self.clio.catalog_requests, 1)

    def test_sends_what_clio_said_with_the_next_question_only(self):
        self.visit(reverse_in('en', 'main:cv'))
        self.assertEqual(self.clio_api('say', 'example-significant'), ['I said this.'])
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()
        self.ask('Hi again')
        self.wait_for_answer(2)

        self.assert_events(self.clio.requests[0]['events'], [('example-significant', '/en/cv/')])
        self.assertNotIn('events', self.clio.requests[1])

    def test_carries_what_clio_said_from_page_to_page(self):
        self.visit(reverse_in('en', 'main:cv'))
        self.clio_api('say', 'example-quiet')

        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()

        self.assert_events(self.clio.requests[0]['events'], [('example-quiet', '/en/cv/')])

    def test_says_nothing_without_the_catalog(self):
        for catalog in [(503, '{"detail": "down"}'), (200, 'not json')]:
            with self.subTest(catalog=catalog):
                self.clio.catalog = catalog
                self.visit(reverse_in('en', 'main:index'))

                self.assertEqual(self.clio_api('say', 'example-significant'), [None])
                self.assertEqual(self.clio_api('ids', ''), [[]])

        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertNotIn('events', self.clio.requests[0])

    def test_remembers_nothing_for_an_unknown_id(self):
        self.visit(reverse_in('en', 'main:index'))

        self.assertEqual(self.clio_api('say', 'nope', None), [None, None])

        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertNotIn('events', self.clio.requests[0])

    def test_leaves_out_catalog_entries_it_cannot_say(self):
        self.visit(reverse_in('en', 'main:index'))

        self.assertEqual(self.clio_api('phrase', 'Bad_Id', 'only-es', 'blank'), [None, None, None])
        self.assertEqual(self.clio_api('say', 'Bad_Id', 'only-es', 'blank'), [None, None, None])
        known = self.clio_api('ids', '')[0]
        self.assertEqual(len(known), 32)
        self.assertFalse({'Bad_Id', 'only-es', 'blank'} & set(known))

        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertNotIn('events', self.clio.requests[0])

    def test_adds_events_to_a_chat_saved_before_there_were_events(self):
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate(
            'sessionStorage.setItem("clio", JSON.stringify('
            '{conversationId: null, messages: [], open: false, waitUntil: 0}))'
        )
        self.page.reload()

        self.clio_api('say', 'example-significant')
        self.open_chat()
        self.ask('Hi')

        expect(self.last_answer()).to_have_text('Hello.')
        self.assert_events(self.clio.requests[0]['events'], [('example-significant', '/en/')])

    def test_says_but_does_not_remember_on_a_page_path_clio_would_reject(self):
        self.visit('/en/No_Such_Page/')

        self.assertEqual(self.clio_api('say', 'example-significant'), ['I said this.'])

        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertNotIn('events', self.clio.requests[0])

    def test_keeps_only_the_latest_events_clio_accepts(self):
        self.visit(reverse_in('en', 'main:index'))
        self.clio_api('say', *[f'cycle-{number:02}' for number in range(1, 26)])
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()

        events = self.clio.requests[0]['events']
        self.assertEqual([event['id'] for event in events], [f'cycle-{number:02}' for number in range(6, 26)])

    def test_keeps_the_events_when_the_question_never_reached_clio(self):
        self.clio.fail()
        self.clio.reply({'detail': 'Bad request.'}, status=400)
        self.visit(reverse_in('en', 'main:index'))
        self.clio_api('say', 'example-significant')
        self.open_chat()

        self.ask('Hi')
        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        self.ask('Hi again')
        expect(self.page.locator('.clio__message--error')).to_have_count(2)
        self.ask('And again')
        self.wait_for_answer()

        self.assert_events(self.clio.requests[0]['events'], [('example-significant', '/en/')])
        self.assertEqual(self.clio.requests[1]['events'], self.clio.requests[0]['events'])
        # Any answer from Clio, even a refusal, ends them
        self.assertNotIn('events', self.clio.requests[2])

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


class ClioAndTheThemeTests(ClioBrowserTestCase):
    """FR65: Clio prefers the dark theme, and says so in a balloon by the theme button (static/js/site.js)."""

    def toggle(self):
        return self.page.locator('.site-theme')

    def balloon(self):
        return self.page.locator('.clio-balloon')

    def said(self):
        return self.page.locator('.clio-balloon__text')

    def is_dark(self):
        return self.page.evaluate('document.documentElement.hasAttribute("dark")')

    def stored(self, key):
        return self.page.evaluate('key => localStorage.getItem(key)', key)

    def store(self, **settings):
        """Sets local storage as an earlier visit left it, and reloads."""
        self.page.evaluate(
            'settings => Object.entries(settings).forEach(([k, v]) => localStorage.setItem(k, v))', settings
        )
        self.page.reload()

    def wait_for_catalog(self):
        self.page.evaluate('clio.ready')

    def events_sent(self):
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        return self.clio.requests[-1].get('events', [])

    def test_protests_once_and_gives_in_on_the_next_click(self):
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()

        self.toggle().click()

        self.assertTrue(self.is_dark())
        expect(self.said()).to_have_text('I prefer the dark.')
        expect(self.balloon()).to_have_attribute('role', 'status')
        self.assertIsNone(self.stored('theme'))

        self.toggle().click()

        self.assertFalse(self.is_dark())
        expect(self.said()).to_have_text('Fine, light.')
        self.assertEqual(self.stored('theme'), 'light')
        self.assertEqual(self.stored('clio-light-chosen'), '1')
        self.assert_events(self.events_sent(), [('theme-protest', '/en/'), ('theme-give-in', '/en/')])

    def test_gives_in_on_a_later_page_of_the_visit(self):
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.said()).to_have_text('I prefer the dark.')

        self.visit(reverse_in('en', 'main:cv'))
        self.wait_for_catalog()
        self.toggle().click()

        self.assertFalse(self.is_dark())
        expect(self.said()).to_have_text('Fine, light.')

    def test_a_returning_light_visitor_opens_light_in_silence(self):
        self.visit(reverse_in('en', 'main:index'))
        self.store(theme='light', **{'clio-light-chosen': '1'})
        self.wait_for_catalog()

        self.assertFalse(self.is_dark())
        expect(self.balloon()).to_have_count(0)
        self.assertEqual(self.events_sent(), [])

    def test_no_protest_for_a_visitor_who_chose_light_before(self):
        self.visit(reverse_in('en', 'main:index'))
        self.store(theme='dark', **{'clio-light-chosen': '1'})
        self.wait_for_catalog()

        self.toggle().click()

        self.assertFalse(self.is_dark())
        expect(self.balloon()).to_have_count(0)

    def test_going_back_to_dark(self):
        self.visit(reverse_in('en', 'main:index'))
        self.store(theme='light', **{'clio-light-chosen': '1'})
        self.wait_for_catalog()

        self.toggle().click()

        self.assertTrue(self.is_dark())
        expect(self.said()).to_have_text('Much better.')
        self.assert_events(self.events_sent(), [('theme-back-to-dark', '/en/')])

    def test_the_third_change_of_the_visit_says_it_keeps_changing(self):
        self.visit(reverse_in('en', 'main:index'))
        self.store(theme='dark', **{'clio-light-chosen': '1'})
        self.wait_for_catalog()

        self.toggle().click()
        expect(self.balloon()).to_have_count(0)
        self.toggle().click()
        expect(self.said()).to_have_text('Much better.')
        self.toggle().click()

        self.assertFalse(self.is_dark())
        expect(self.said()).to_have_text('Make up your mind?')

    def test_the_protest_is_not_a_change(self):
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()

        self.toggle().click()  # protest
        self.toggle().click()  # light, change 1
        expect(self.said()).to_have_text('Fine, light.')
        self.toggle().click()  # dark, change 2

        expect(self.said()).to_have_text('Much better.')

    def test_a_system_that_asks_for_light_opens_light(self):
        self.new_page(color_scheme='light')
        self.visit(reverse_in('en', 'main:index'))

        self.assertFalse(self.is_dark())
        expect(self.said()).to_have_text('Your system asked for light.')

        # Once per visit
        self.page.reload()
        self.wait_for_catalog()
        expect(self.balloon()).to_have_count(0)

        # And no protest on the way back to light
        self.toggle().click()
        self.assertTrue(self.is_dark())
        expect(self.said()).to_have_text('Much better.')
        self.toggle().click()
        self.assertFalse(self.is_dark())

    def test_a_stored_theme_wins_over_the_system(self):
        self.new_page(color_scheme='light')
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('sessionStorage.clear()')
        self.store(theme='dark')
        self.wait_for_catalog()

        self.assertTrue(self.is_dark())
        expect(self.balloon()).to_have_count(0)

    def test_without_the_catalog_the_toggle_just_switches(self):
        self.clio.catalog = (503, '{"detail": "down"}')
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()

        self.toggle().click()

        self.assertFalse(self.is_dark())
        self.assertEqual(self.stored('theme'), 'light')
        expect(self.balloon()).to_have_count(0)
        self.assertEqual(self.events_sent(), [])

    def test_a_click_before_the_catalog_is_not_a_choice_of_light(self):
        self.clio.hold_catalog = True
        self.visit(reverse_in('en', 'main:index'))

        self.toggle().click()

        self.assertFalse(self.is_dark())
        self.assertEqual(self.stored('theme'), 'light')
        self.assertIsNone(self.stored('clio-light-chosen'))
        expect(self.balloon()).to_have_count(0)

        # So the one protest is still to come
        self.clio.release_catalog()
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.said()).to_have_text('Much better.')
        self.toggle().click()
        self.assertTrue(self.is_dark())
        expect(self.said()).to_have_text('I prefer the dark.')

    @override_settings(CLIO_URL='')
    def test_without_the_widget_the_toggle_just_switches(self):
        errors = []
        self.page.on('pageerror', lambda error: errors.append(error))
        self.visit(reverse_in('en', 'main:index'))
        self.assertIsNone(self.page.evaluate('window.clio'))

        self.toggle().click()

        self.assertFalse(self.is_dark())
        self.assertEqual(self.stored('theme'), 'light')
        self.toggle().click()
        self.assertTrue(self.is_dark())
        self.assertEqual(self.stored('theme'), 'dark')
        self.assertEqual(errors, [])

    def test_without_session_storage_the_toggle_just_switches(self):
        self.page.add_init_script(
            'Object.defineProperty(window, "sessionStorage", {get() { throw new Error("refused"); }})'
        )
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()

        self.toggle().click()

        self.assertFalse(self.is_dark())
        expect(self.balloon()).to_have_count(0)

    def test_each_phrase_shows_once_per_visit(self):
        self.visit(reverse_in('en', 'main:index'))
        self.assertEqual(self.clio_api('balloon', 'theme-back-to-dark', 'theme-back-to-dark'), ['Much better.', None])

        self.visit(reverse_in('en', 'main:cv'))
        self.assertEqual(self.clio_api('balloon', 'theme-back-to-dark', 'nope'), [None, None])

    def test_the_balloon_closes_without_taking_the_focus(self):
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()
        self.toggle().focus()
        self.toggle().press('Enter')

        expect(self.said()).to_have_text('I prefer the dark.')
        expect(self.toggle()).to_be_focused()
        close = self.balloon().get_by_role('button', name='Close')
        expect(close).to_have_count(1)

        close.click()
        expect(self.balloon()).to_have_count(0)
        # The focus was on the close button: it goes back to the toggle, not to the page
        expect(self.toggle()).to_be_focused()

        self.toggle().focus()
        self.toggle().press('Enter')
        expect(self.said()).to_have_text('Fine, light.')
        self.page.keyboard.press('Escape')
        expect(self.balloon()).to_have_count(0)
        expect(self.toggle()).to_be_focused()

    def test_the_balloon_closes_by_itself(self):
        self.page.clock.install()
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.balloon()).to_have_count(1)

        self.page.clock.run_for(7000)
        expect(self.balloon()).to_have_count(1)
        self.page.clock.run_for(1500)
        expect(self.balloon()).to_have_count(0)

    def test_the_balloon_waits_while_the_pointer_is_on_it(self):
        self.page.clock.install()
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.said()).to_have_text('I prefer the dark.')

        self.balloon().hover()
        self.page.clock.run_for(9000)
        expect(self.balloon()).to_have_count(1)

        self.page.mouse.move(0, 0)
        self.page.clock.run_for(8500)
        expect(self.balloon()).to_have_count(0)

    def test_the_balloon_has_a_translated_close_button(self):
        self.visit(reverse_in('es', 'main:index'))
        self.wait_for_catalog()
        self.toggle().click()

        expect(self.said()).to_have_text('Prefiero lo oscuro.')
        expect(self.balloon().get_by_role('button', name='Cerrar')).to_have_count(1)

    def test_the_balloon_sits_below_the_header(self):
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.said()).to_have_text('I prefer the dark.')

        header = self.page.locator('.site-header').bounding_box()
        box = self.balloon().bounding_box()
        toggle = self.toggle().bounding_box()
        self.assertGreaterEqual(box['y'], header['y'] + header['height'])
        self.assertLessEqual(box['x'] + box['width'], self.page.viewport_size['width'])
        self.assertAlmostEqual(box['x'] + box['width'], toggle['x'] + toggle['width'], delta=1)

    def test_the_balloon_goes_by_clios_sprite_when_one_is_on_screen(self):
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate(
            """() => {
                const sprite = document.createElement('button');
                sprite.setAttribute('data-clio-sprite', '');
                sprite.style.cssText = 'position: fixed; left: 40px; top: 300px; width: 48px; height: 64px';
                document.body.append(sprite);
            }"""
        )
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.said()).to_have_text('I prefer the dark.')

        box = self.balloon().bounding_box()
        self.assertAlmostEqual(box['y'], 300 + 64 + 8, delta=1)
        self.assertLess(box['x'], 100)
