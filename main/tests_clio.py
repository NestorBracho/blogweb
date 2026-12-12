"""Clio's chat widget (static/js/clio.js) in a real browser, against a stand-in for Clio's API.

Playwright answers the requests to CLIO_URL itself, so no test reaches the real Clio; the Content-Security-Policy
still sees them go to Clio's address. Without Playwright's Chromium (`playwright install chromium`) the tests are
skipped, unless REQUIRE_BROWSER_TESTS is set, as in the CI, where a missing browser fails them instead.
"""

import json
import os
import re
import unittest
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings

from config.testing import create_post, reverse_in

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
        # The tab title phrases of catalog v4 (FR64); tab-absence-line only says the API's line was shown
        {
            'id': entry_id,
            'kind': 'event',
            'significant': True,
            'label': entry_id,
            'phrases': {'es': es, 'en': en},
        }
        for entry_id, es, en in [
            ('tab-absence-line', 'Sobre {topic}, te decía…', 'About {topic}, I was saying…'),
            ('tab-keeps-talking-1', 'Como te decía…', 'As I was saying…'),
            ('tab-keeps-talking-2', '…y por eso— ¿hola?', "…and that's why— hello?"),
            ('tab-notices-1', 'Con la palabra en la boca.', 'Left mid-sentence.'),
            ('tab-notices-2', 'Le explico a la estantería.', 'Explaining it to the shelf.'),
            ('tab-notices-3', 'Termino la frase para mí.', "I'll finish that myself."),
            ('tab-accepts-1', 'No pasa nada. Estoy bien.', "It's fine. I'm fine."),
            ('tab-accepts-2', 'Ya volverá. Siempre vuelven.', 'They always come back.'),
            ('tab-accepts-3', 'Archivo esto como pausa.', 'Filing this under pause.'),
        ]
    ]
    + [
        # The owl's entries of catalog v4 (FR67): the first click is a trigger turn, the cycles are events
        {
            'id': 'owl-first-click',
            'kind': 'trigger',
            'significant': False,
            'label': 'The visitor clicked your owl, perched on this page, for the first time on this page',
            'phrases': {'es': 'Le das un toque a la lechuza.', 'en': 'You poke the owl.'},
        },
    ]
    + [
        {
            'id': f'owl-cycle-{number}',
            'kind': 'event',
            'significant': True,
            'label': f'The visitor clicked your owl on this page again (round {number} of 5)',
            'phrases': {'es': es, 'en': en},
        }
        for number, (es, en) in enumerate(
            [
                ('¿Sí?', 'Yes?'),
                ('Eso era un ala.', 'That was a wing.'),
                ('¿Comprobando si estoy viva? Técnicamente, no.', "Checking if I'm alive? Technically, no."),
                ('Me doy la vuelta. Con dignidad.', "I'm turning around. With dignity."),
                ('Me mudo de directorio.', 'Moving to another directory.'),
            ],
            start=1,
        )
    ]
    + [
        # Clio's memory between visits (FR68-FR73): the trigger of catalog v5, and the balloons the widget asks for
        {
            'id': 'returning-visitor',
            'kind': 'trigger',
            'significant': False,
            'label': 'The visitor came back for another visit and opened the chat',
            'phrases': {'es': 'Vuelves a pasar por aquí.', 'en': 'You come back.'},
        },
    ]
    + [
        {
            'id': entry_id,
            'kind': 'event',
            'significant': True,
            'label': entry_id,
            'phrases': {'es': es, 'en': en},
        }
        for entry_id, es, en in [
            ('welcome-same-day', 'Otra vez hoy.', 'Back again today.'),
            ('welcome-long-absence', 'Cuánto tiempo.', 'Long time no see.'),
            ('memory-expired', 'Tu ficha caducó.', 'Your record expired.'),
        ]
        + [(f'welcome-visit-{number}', f'Visita {number}.', f'Visit {number}.') for number in [2, 3, 5, 7, 10, 15, 20]]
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


def answer(text, reason='answered', sources=(), conversation_id=CONVERSATION, absence_line=None, navigation=None):
    return {
        'conversation_id': conversation_id,
        'answer': text,
        'reason': reason,
        'sources': list(sources),
        'absence_line': absence_line,
        'navigation': navigation,
    }


class FakeClio:
    """Answers the widget's requests in order with the replies queued, and keeps what it was sent."""

    def __init__(self):
        self.requests = []
        self.replies = []

        # When set, the questions wait in held_questions until release_questions()
        self.hold_questions = False
        self.held_questions = []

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
        if self.hold_questions:
            self.held_questions.append(route)
            return
        self.answer(route)

    def answer(self, route):
        reply = self.replies.pop(0) if self.replies else (200, answer('Hello.'), {})
        if reply is None:
            route.abort()
            return
        status, body, headers = reply
        route.fulfill(
            status=status, headers={**CORS, **headers}, content_type='application/json', body=json.dumps(body)
        )

    def release_questions(self):
        self.hold_questions = False
        while self.held_questions:
            self.answer(self.held_questions.pop(0))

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
        """Opens the chat as a keyboard does it, with /: there is no launcher (FR85)."""
        expect(self.page.locator('[data-clio]')).to_have_attribute('data-started', '')
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        expect(self.page.locator('.clio__panel')).to_be_visible()

    def menu(self):
        return self.page.locator('#clio-menu')

    def open_menu(self):
        self.page.locator('[data-clio-menu-button]').click()
        expect(self.menu()).to_be_visible()

    def new_conversation(self):
        self.open_menu()
        self.menu().get_by_role('button', name='New conversation').click()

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
        self.assertEqual(len(known), 58)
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
                    'memory': 'off',
                }
            ],
        )

    def test_speaks_the_language_of_the_page(self):
        self.visit(reverse_in('es', 'main:index'))

        expect(self.page.locator('[data-clio-owl-label]')).to_have_text('> pregunta')
        expect(self.page.locator('[data-clio-owl-tooltip]')).to_have_text(re.compile(r'^\s*pregúntale\s+pulsa /\s*$'))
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

        self.new_conversation()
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
        expect(self.page.locator('[data-clio-owl]')).to_be_focused()
        expect(self.page.locator('[data-clio-owl]')).to_have_attribute('aria-expanded', 'false')

    def test_the_head_says_clio_is_an_ai(self):
        for language, label, disclosure in [
            ('en', 'Clio · AI', 'Clio is an AI and can get things wrong'),
            ('es', 'Clio · IA', 'Clio es una IA y puede equivocarse'),
        ]:
            with self.subTest(language=language):
                self.visit(reverse_in(language, 'main:index'))
                self.open_chat()
                title = self.page.locator('.clio__title')
                tooltip = self.page.get_by_role('tooltip')

                expect(title).to_have_text(label)
                expect(self.page.get_by_role('dialog')).to_have_accessible_description(disclosure)
                expect(tooltip).to_be_hidden()

                title.hover()
                expect(tooltip).to_have_text(disclosure)
                expect(tooltip).to_be_visible()
                self.page.locator('.clio__log').hover()
                expect(tooltip).to_be_hidden()

                title.focus()
                expect(tooltip).to_be_visible()
                expect(title).to_have_accessible_description(disclosure)
                self.page.locator('[data-clio-close]').click()

    def test_the_menu_is_translated_and_links_the_privacy_policy(self):
        for language, options, items in [
            ('en', 'Chat options', ['New conversation', 'Remember me in this browser', 'Privacy']),
            ('es', 'Opciones del chat', ['Nueva conversación', 'Recuérdame en este navegador', 'Privacidad']),
        ]:
            with self.subTest(language=language):
                self.visit(reverse_in(language, 'main:index'))
                self.open_chat()

                self.page.get_by_role('button', name=options).click()

                expect(self.menu().get_by_role('button', name=items[0])).to_be_visible()
                expect(self.menu().get_by_role('checkbox', name=items[1])).not_to_be_checked()
                expect(self.menu().locator('#clio-memory-note')).to_be_visible()
                privacy = self.menu().get_by_role('link', name=items[2])
                expect(privacy).to_have_attribute('href', reverse_in(language, 'main:privacy'))
                self.page.locator('[data-clio-close]').click()

    def test_the_menu_works_from_the_keyboard(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        button = self.page.get_by_role('button', name='Chat options')
        expect(button).to_have_attribute('aria-controls', 'clio-menu')
        expect(button).to_have_attribute('aria-expanded', 'false')

        self.page.locator('.clio__title').focus()
        self.page.keyboard.press('Tab')
        expect(button).to_be_focused()
        self.page.keyboard.press('Enter')

        expect(self.menu()).to_be_visible()
        expect(button).to_have_attribute('aria-expanded', 'true')

        # Escape closes the menu first, then the panel
        self.page.keyboard.press('Tab')
        expect(self.menu().get_by_role('button', name='New conversation')).to_be_focused()
        self.page.keyboard.press('Escape')
        expect(self.menu()).to_be_hidden()
        expect(button).to_have_attribute('aria-expanded', 'false')
        expect(button).to_be_focused()
        expect(self.page.locator('.clio__panel')).to_be_visible()

        self.page.keyboard.press('Escape')
        expect(self.page.locator('.clio__panel')).to_be_hidden()
        expect(self.page.locator('[data-clio-owl]')).to_be_focused()

    def test_a_click_outside_closes_the_menu(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()

        self.page.locator('.clio__log').click(position={'x': 5, 'y': 5})

        expect(self.menu()).to_be_hidden()
        expect(self.page.locator('.clio__panel')).to_be_visible()

    def test_clicking_the_menu_button_again_closes_the_menu(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()
        button = self.page.get_by_role('button', name='Chat options')

        button.click()

        expect(self.menu()).to_be_hidden()
        expect(button).to_have_attribute('aria-expanded', 'false')
        expect(button).to_be_focused()

    def test_tabbing_out_of_the_menu_closes_it(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()
        self.menu().get_by_role('link', name='Privacy').focus()

        self.page.keyboard.press('Tab')

        expect(self.menu()).to_be_hidden()
        expect(self.page.get_by_role('button', name='Chat options')).to_have_attribute('aria-expanded', 'false')
        expect(self.page.locator('[data-clio-close]')).to_be_focused()

    def test_new_conversation_closes_the_menu_and_focuses_the_field(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hello')
        self.wait_for_answer()

        self.new_conversation()

        expect(self.menu()).to_be_hidden()
        expect(self.page.locator('.clio__input')).to_be_focused()
        expect(self.page.locator('.clio__message--user')).to_have_count(0)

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
        # Without the owl on screen, the balloon goes by what Clio talks about
        self.page.evaluate('document.querySelector("[data-clio-owl]").hidden = true')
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
                document.querySelector('[data-clio-owl]').hidden = true;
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

    def test_the_balloon_goes_by_the_owl(self):
        self.visit(reverse_in('en', 'main:index'))
        self.wait_for_catalog()
        self.toggle().click()
        expect(self.said()).to_have_text('I prefer the dark.')

        # The owl perches at the bottom, so the balloon goes above her
        owl = self.page.locator('[data-clio-owl]').bounding_box()
        box = self.balloon().bounding_box()
        self.assertAlmostEqual(box['y'] + box['height'], owl['y'] - 8, delta=1)
        self.assertLess(box['x'], 100)

        # She is fixed, and so is the balloon by her
        self.assertGreater(self.page.evaluate('() => { window.scrollBy(0, 600); return window.scrollY; }'), 0)
        self.assertEqual(self.balloon().bounding_box(), box)


def tab_phrases(prefix, language='en'):
    """The fake catalog's tab phrases with that id prefix, by id."""
    return {entry['id']: entry['phrases'][language] for entry in CATALOG['entries'] if entry['id'].startswith(prefix)}


def one_of(texts):
    return re.compile('^(?:' + '|'.join(re.escape(text) for text in texts) + ')$')


KEEPS_TALKING = tab_phrases('tab-keeps-talking-')
NOTICES = tab_phrases('tab-notices-')
ACCEPTS = tab_phrases('tab-accepts-')


class ClioInTheTabTitleTests(ClioBrowserTestCase):
    """FR64/NFR24: while the visitor is away from the tab, Clio keeps talking in its title."""

    def setUp(self):
        super().setUp()
        self.page.clock.install()

    def set_visibility(self, state):
        """Playwright's page never really hides, so the document says it is hidden or visible, and tells the page."""
        self.page.evaluate(
            """state => {
                Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => state});
                Object.defineProperty(document, 'hidden', {configurable: true, get: () => state === 'hidden'});
                document.dispatchEvent(new Event('visibilitychange'));
            }""",
            state,
        )

    def hide(self):
        self.set_visibility('hidden')

    def show(self):
        self.set_visibility('visible')

    def visit_and_wait(self, path):
        self.visit(path)
        self.page.evaluate('clio.ready')
        return self.page.title()

    def ask_and_wait(self, question):
        if self.page.locator('.clio__panel').is_hidden():
            self.open_chat()
        answers = self.page.locator('.clio__message--clio:not(.clio__message--welcome)').count()
        self.ask(question)
        self.wait_for_answer(answers + 1)

    def chat(self, reply):
        self.clio.reply(reply)
        self.ask_and_wait('Hi')

    def events_sent(self):
        self.ask_and_wait('And now?')
        return self.clio.requests[-1].get('events', [])

    def assert_title_stays(self, title, milliseconds=1000):
        self.page.clock.run_for(milliseconds)
        self.assertEqual(self.page.title(), title)

    def test_the_first_step_continues_the_last_answer(self):
        path = reverse_in('es', 'main:cv')
        self.visit_and_wait(path)
        self.chat(answer('Te cuento.', absence_line='Sobre CV, te decía…'))

        self.hide()

        expect(self.page).to_have_title('Sobre CV, te decía…')
        self.show()
        self.assert_events(self.events_sent(), [('tab-absence-line', path)])

    def test_without_a_conversation_she_keeps_talking(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))

        self.hide()

        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))
        shown = self.page.title()
        self.show()
        events = self.events_sent()
        self.assertEqual(len(events), 1)
        self.assertEqual(KEEPS_TALKING[events[0]['id']], shown)

    def test_a_new_conversation_drops_the_line(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.chat(answer('Sure.', absence_line='About CV, I was saying…'))

        self.new_conversation()
        self.hide()

        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))

    def test_a_null_line_gives_the_generic_first_step(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.chat(answer('Sure.', absence_line='About CV, I was saying…'))
        self.chat(answer('And more.'))

        self.hide()

        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))

    def test_the_arc_and_only_its_last_phrase_reach_clio(self):
        path = reverse_in('en', 'main:case-detail', slug='this-site')
        original = self.visit_and_wait(path)

        self.hide()
        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))
        self.assert_title_stays(self.page.title(), 28000)
        self.page.clock.run_for(2000)
        expect(self.page).to_have_title(one_of(NOTICES.values()))
        self.page.clock.run_for(90000)
        expect(self.page).to_have_title(one_of(ACCEPTS.values()))
        shown = self.page.title()
        self.show()
        expect(self.page).to_have_title(original)

        events = self.events_sent()
        self.assertEqual(self.clio.requests[-1]['page_title'], 'This site')
        self.assert_events(events, [(events[0]['id'], path)])
        self.assertEqual(ACCEPTS[events[0]['id']], shown)

    def test_back_on_the_tab_the_title_returns_and_the_arc_stops(self):
        original = self.visit_and_wait(reverse_in('en', 'main:index'))
        self.hide()
        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))
        shown = self.page.title()

        self.show()

        expect(self.page).to_have_title(original)
        self.assert_title_stays(original, 180000)
        # Only the phrase that was shown, none of the steps that never came
        self.assertEqual([KEEPS_TALKING.get(event['id']) for event in self.events_sent()], [shown])

    def test_pageshow_brings_the_title_back(self):
        original = self.visit_and_wait(reverse_in('en', 'main:index'))
        self.hide()
        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))

        self.page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")

        expect(self.page).to_have_title(original)

    def test_a_line_in_another_language_is_not_used(self):
        self.visit_and_wait(reverse_in('es', 'main:index'))
        self.chat(answer('Claro.', absence_line='Sobre CV, te decía…'))

        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.hide()

        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))

    def test_a_line_too_long_is_skipped(self):
        self.visit_and_wait(reverse_in('es', 'main:index'))
        self.chat(answer('Claro.', absence_line='Sobre la experiencia profesional, te decía…'))

        self.hide()

        expect(self.page).to_have_title(one_of(tab_phrases('tab-keeps-talking-', 'es').values()))

    def test_a_phrase_too_long_or_with_invisible_characters_is_skipped_never_cut(self):
        catalog = json.loads(json.dumps(CATALOG))
        for entry in catalog['entries']:
            if entry['id'] == 'tab-keeps-talking-1':
                entry['phrases']['en'] = 'As I was saying, before you went away…'
            elif entry['id'] == 'tab-keeps-talking-2':
                entry['phrases']['en'] = 'As I was\u200b saying…'
        self.clio.catalog = (200, json.dumps(catalog))
        original = self.visit_and_wait(reverse_in('en', 'main:index'))

        self.hide()

        self.assert_title_stays(original, 29000)
        self.page.clock.run_for(1000)
        expect(self.page).to_have_title(one_of(NOTICES.values()))

    def test_without_the_catalog_the_title_never_changes(self):
        self.clio.catalog = (503, '{"detail": "down"}')
        original = self.visit_and_wait(reverse_in('en', 'main:index'))

        self.hide()

        self.assert_title_stays(original, 180000)
        self.show()
        self.assertEqual(self.events_sent(), [])

    @override_settings(CLIO_URL='')
    def test_without_the_widget_the_title_never_changes(self):
        self.visit(reverse_in('en', 'main:index'))
        original = self.page.title()

        self.hide()

        self.assert_title_stays(original, 180000)

    def test_leaving_the_page_is_not_leaving_the_tab(self):
        # Leaving a page hides it too, in the same task as pagehide, which may come after visibilitychange and
        # must cancel the arc
        original = self.visit_and_wait(reverse_in('en', 'main:index'))

        self.page.evaluate(
            """() => {
                Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});
                Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                document.dispatchEvent(new Event('visibilitychange'));
                window.dispatchEvent(new PageTransitionEvent('pagehide', {persisted: true}));
            }"""
        )

        self.assert_title_stays(original, 180000)
        self.page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
        self.show()
        self.assertEqual(self.events_sent(), [])

    def test_only_the_last_tab_phrase_joins_the_other_events(self):
        path = reverse_in('en', 'main:index')
        self.visit_and_wait(path)
        self.clio_api('say', 'example-significant')

        self.hide()
        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))
        self.show()
        self.hide()
        self.page.clock.run_for(30000)
        expect(self.page).to_have_title(one_of(NOTICES.values()))
        shown = self.page.title()
        self.show()

        events = self.events_sent()
        self.assert_events(events, [('example-significant', path), (events[1]['id'], path)])
        self.assertEqual(NOTICES[events[1]['id']], shown)

    def test_no_absence_line_without_its_catalog_entry(self):
        catalog = json.loads(json.dumps(CATALOG))
        catalog['entries'] = [entry for entry in catalog['entries'] if entry['id'] != 'tab-absence-line']
        self.clio.catalog = (200, json.dumps(catalog))
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.chat(answer('Sure.', absence_line='About CV, I was saying…'))

        self.hide()

        expect(self.page).to_have_title(one_of(KEEPS_TALKING.values()))
        self.show()
        self.assertTrue(all(event['id'].startswith('tab-keeps-talking-') for event in self.events_sent()))

    def test_the_absence_line_limit_counts_characters_not_code_units(self):
        fits = 'About \U0001f4c4 resum, I was saying…'
        too_long = 'About \U0001f4c4 resume, I was saying…'
        invisible = 'About C​V, I was saying…'
        self.assertEqual((len(fits), len(too_long)), (28, 29))
        for line, expected in [(fits, fits), (too_long, None), (invisible, None)]:
            with self.subTest(line=line):
                self.new_page(color_scheme='dark')
                self.page.clock.install()
                self.visit_and_wait(reverse_in('en', 'main:index'))
                self.chat(answer('Sure.', absence_line=line))

                self.hide()

                expect(self.page).to_have_title(expected or one_of(KEEPS_TALKING.values()))
                self.show()


class ClioTheOwlTests(ClioBrowserTestCase):
    """FR67/FR85/NFR24: Clio as an owl on the page (templates/lib/_clio_owl.html, static/js/clio-owl.js).

    At Playwright's 1280×720 the page's margin is too narrow for the rail: she is on the fixed perch, bottom left.
    """

    NAME = 'Clio, the archive’s owl'

    def owl(self):
        return self.page.get_by_role('button', name=self.NAME)

    def lines(self):
        """Clio's lines from the catalog in the log: the owl's cycles."""
        return self.page.locator('.clio__message--line')

    def visit_and_wait(self, path):
        self.visit(path)
        self.page.evaluate('clio.ready')
        expect(self.owl()).to_be_visible()
        # Her sprite sheet is in
        expect(self.owl()).to_have_attribute('data-animation', 'posada')

    def poke(self, times=1):
        for _ in range(times):
            self.owl().click()

    def first_poke(self):
        """The first click and its answer; the chat stays open, so the next clicks run the cycles."""
        self.poke()
        self.wait_for_answer()
        expect(self.owl()).to_have_attribute('data-perch', 'panel')

    def animation(self):
        return self.owl().get_attribute('data-animation')

    def settled_box(self):
        """The owl's box once she stops moving: her landing timer and the CSS transition both take 0.6 s."""
        box = self.owl().bounding_box()
        for _ in range(40):
            self.page.wait_for_timeout(50)
            previous, box = box, self.owl().bounding_box()
            if box == previous:
                return box
        self.fail('The owl never settled')

    def panel_box(self):
        return self.page.locator('.clio__panel').bounding_box()

    def test_is_a_button_with_a_translated_name(self):
        for language, name in [('en', self.NAME), ('es', 'Clío, la lechuza del archivo')]:
            with self.subTest(language=language):
                self.visit(reverse_in(language, 'main:index'))
                owl = self.page.get_by_role('button', name=name)
                expect(owl).to_be_visible()
                expect(owl).to_have_attribute('type', 'button')
                expect(owl).to_have_count(1)

    def test_the_first_click_asks_clio_with_a_trigger(self):
        self.clio.reply(answer('Hoo. Need something?'))
        self.visit_and_wait(reverse_in('en', 'main:cv'))

        self.poke()

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.last_answer()).to_have_text('Hoo. Need something?')
        stage = self.page.locator('.clio__message--stage')
        expect(stage).to_have_text('You poke the owl.')
        expect(self.page.locator('.clio__message--user')).to_have_count(0)
        self.assertEqual(
            self.clio.requests,
            [
                {
                    'trigger': 'owl-first-click',
                    'page_language': 'en',
                    'conversation_id': None,
                    'page_path': '/en/cv/',
                    'page_title': 'Nestor Bracho',
                    'memory': 'off',
                }
            ],
        )

    def test_the_first_click_fails_like_a_question(self):
        self.clio.reply({'detail': 'Clio is unavailable right now.'}, status=503)
        self.visit_and_wait(reverse_in('en', 'main:index'))

        self.poke()

        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        expect(self.page.locator('.clio__message--stage')).to_have_text('You poke the owl.')

    def test_the_first_click_only_opens_the_chat_when_clio_is_off(self):
        self.clio.reply(answer('Clio is off right now.', reason='disabled'))
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.page.locator('[data-clio-close]').click()

        self.poke()

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.page.locator('.clio__message--stage')).to_have_count(0)
        self.assertEqual(len(self.clio.requests), 1)

    def test_a_first_click_that_only_opened_the_chat_is_still_the_first(self):
        self.clio.reply(answer('Too many messages.', reason='rate_limited'), status=429, headers={'Retry-After': '1'})
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hi')
        expect(self.page.locator('.clio__send')).to_be_disabled()
        self.page.locator('[data-clio-close]').click()

        # Waiting after the 429: it opens the chat and sends nothing
        self.poke()
        expect(self.page.locator('.clio__panel')).to_be_visible()
        self.assertEqual(len(self.clio.requests), 1)
        expect(self.lines()).to_have_count(0)

        # Once the wait is over, the next click is the first one
        expect(self.page.locator('.clio__send')).to_be_enabled(timeout=4000)
        self.page.locator('[data-clio-close]').click()
        self.poke()
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[1]['trigger'], 'owl-first-click')

    def test_after_the_first_click_a_click_opens_the_chat_and_sends_nothing(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.first_poke()
        self.page.locator('[data-clio-close]').click()

        self.poke()

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.page.locator('.clio__input')).to_be_focused()
        expect(self.lines()).to_have_count(0)
        self.assertEqual(len(self.clio.requests), 1)

    def test_the_first_cycle_says_in_the_log_plays_and_hops(self):
        self.visit_and_wait(reverse_in('en', 'main:cv'))
        self.first_poke()
        panel = self.panel_box()
        box = self.settled_box()
        # On the panel's top edge, at its left corner, her feet (row 40) on its border
        self.assertAlmostEqual(box['x'], panel['x'] + 8, delta=1)
        self.assertAlmostEqual(box['y'], panel['y'] - 40, delta=1)

        self.poke()
        expect(self.lines()).to_have_text(['Yes?'])
        # Clio's line, not a balloon, and no model call
        expect(self.page.locator('.clio-balloon')).to_have_count(0)
        self.assertEqual(len(self.clio.requests), 1)

        self.poke()
        self.assertEqual(self.animation(), 'ciclo1')

        # A hop: takeoff, flight, landing (§5.1), the sheet's stand-ins while the new sprites are to come (§11.3)
        self.page.evaluate(RECORD_OWL)
        self.poke()
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        self.assertEqual(self.page.evaluate('window.owlLog'), ['despegue', 'vuelo', 'aterrizaje', 'posada'])
        box = self.settled_box()
        self.assertAlmostEqual(box['x'] + box['width'], panel['x'] + panel['width'] - 8, delta=1)
        self.assertAlmostEqual(box['y'], panel['y'] - 40, delta=1)

        # Cycle 2 hops back
        self.poke(3)
        expect(self.lines()).to_have_text(['Yes?', 'That was a wing.'])
        self.assertAlmostEqual(self.settled_box()['x'], panel['x'] + 8, delta=1)

    def test_on_the_panel_she_never_covers_its_head(self):
        self.visit_and_wait(reverse_in('en', 'main:cv'))
        self.first_poke()
        self.settled_box()

        # Her box ends at her feet: the title under her corner is reachable, and so is everything else in the head
        title = self.page.locator('.clio__title')
        title.hover()
        expect(self.page.get_by_role('tooltip', name='Clio is an AI and can get things wrong')).to_be_visible()
        owl = self.owl().bounding_box()
        head = self.page.locator('.clio__head').bounding_box()
        self.assertLessEqual(owl['y'] + owl['height'], head['y'] + 1)

    def test_the_cycles_are_events_for_the_next_question(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.first_poke()

        self.poke(4)  # cycle 1, and cycle 2's first click
        expect(self.lines()).to_have_text(['Yes?', 'That was a wing.'])
        self.ask('Hi')
        self.wait_for_answer(2)

        self.assertNotIn('events', self.clio.requests[0])
        self.assert_events(self.clio.requests[1]['events'], [('owl-cycle-1', '/en/'), ('owl-cycle-2', '/en/')])
        self.assertNotIn('message', self.clio.requests[0])
        self.assertEqual(self.clio.requests[1]['message'], 'Hi')

    def test_the_fourth_cycle_turns_her_around(self):
        self.new_page(color_scheme='dark', reduced_motion='reduce')
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.first_poke()

        self.poke(9)
        self.poke()

        expect(self.lines().last).to_have_text("I'm turning around. With dignity.")
        espaldas = self.page.evaluate(
            """async () => {
                const sheet = await (await fetch(document.querySelector('[data-clio-owl]').dataset.sprites)).json();
                return sheet.frames.espaldas;
            }"""
        )
        frame = self.owl().locator('.clio-sprite__frame')
        self.assertEqual(frame.evaluate('f => f.style.getPropertyValue("--x")'), str(espaldas['x']))
        self.assertEqual(frame.evaluate('f => f.style.getPropertyValue("--y")'), str(espaldas['y']))

    def test_the_fifth_cycle_flies_her_off_the_panel_to_her_perch(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.first_poke()

        self.poke(12)
        self.poke()

        expect(self.lines().last).to_have_text('Moving to another directory.')
        expect(self.owl()).to_have_attribute('data-perch', 'low')
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        owl = self.settled_box()
        self.assertEqual((owl['x'], owl['y'] + owl['height']), (16, 720 - 16))
        expect(self.page.locator('.clio__panel')).to_be_visible()

        # From now on she stays: with the chat open a click focuses its field, closed it opens it
        self.page.locator('[data-clio-menu-button]').focus()
        self.poke()
        expect(self.page.locator('.clio__input')).to_be_focused()
        self.page.locator('[data-clio-close]').click()
        self.poke()
        expect(self.page.locator('.clio__panel')).to_be_visible()
        self.page.wait_for_timeout(700)
        expect(self.owl()).to_have_attribute('data-perch', 'low')
        expect(self.lines()).to_have_count(5)
        self.assertEqual(len(self.clio.requests), 1)

    def test_with_reduced_motion_she_does_not_fly(self):
        self.new_page(color_scheme='dark', reduced_motion='reduce')
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.page.evaluate(
            """() => {
                window.owlAnimations = [];
                const owl = document.querySelector('[data-clio-owl]');
                new MutationObserver(() => window.owlAnimations.push(owl.dataset.animation))
                    .observe(owl, {attributes: true, attributeFilter: ['data-animation']});
            }"""
        )
        expect(self.owl()).to_have_attribute('data-perch', 'low')
        self.first_poke()

        self.poke(3)

        panel = self.panel_box()
        self.assertEqual(self.owl().evaluate('owl => getComputedStyle(owl).transitionDuration'), '0s')
        self.assertNotIn('vuelo', self.page.evaluate('window.owlAnimations'))
        box = self.owl().bounding_box()
        self.assertAlmostEqual(box['x'] + box['width'], panel['x'] + panel['width'] - 8, delta=1)

        # Closing: at her perch at once
        self.page.keyboard.press('Escape')
        self.assertEqual(self.owl().bounding_box()['x'], 16)
        self.assertNotIn('vuelo', self.page.evaluate('window.owlAnimations'))

    def test_a_reload_starts_over(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.first_poke()
        self.poke(4)
        expect(self.lines()).to_have_text(['Yes?', 'That was a wing.'])
        self.page.locator('[data-clio-close]').click()

        self.page.reload()
        self.page.evaluate('clio.ready')
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        self.poke()
        self.wait_for_answer(2)
        self.poke()

        self.assertEqual(self.clio.requests[1]['trigger'], 'owl-first-click')
        expect(self.lines()).to_have_text(['Yes?', 'That was a wing.', 'Yes?'])

    def test_without_the_catalog_she_moves_in_silence(self):
        self.clio.catalog = (503, '{"detail": "down"}')
        self.visit_and_wait(reverse_in('en', 'main:index'))

        self.first_poke()
        self.poke()
        self.poke()

        self.assertEqual(self.clio.requests[0]['trigger'], 'owl-first-click')
        expect(self.page.locator('.clio__message--stage')).to_have_count(0)
        self.assertEqual(self.animation(), 'ciclo1')
        expect(self.lines()).to_have_count(0)
        self.ask('Hi')
        self.wait_for_answer(2)
        self.assertNotIn('events', self.clio.requests[1])

    def test_works_from_the_keyboard(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.owl().focus()
        self.page.keyboard.press('Enter')
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['trigger'], 'owl-first-click')
        expect(self.page.locator('.clio__input')).to_be_focused()

        # With the chat open, the cycles don't move the focus
        self.owl().focus()
        self.page.keyboard.press('Space')
        expect(self.lines()).to_have_text(['Yes?'])
        expect(self.owl()).to_be_focused()
        self.page.keyboard.press('Enter')
        self.page.keyboard.press('Enter')
        expect(self.owl()).to_be_focused()
        panel = self.panel_box()
        self.assertAlmostEqual(self.settled_box()['x'] + 48, panel['x'] + panel['width'] - 8, delta=1)

        # Escape closes the chat, and she keeps the focus at her perch
        self.page.keyboard.press('Escape')
        expect(self.page.locator('.clio__panel')).to_be_hidden()
        expect(self.owl()).to_be_focused()
        expect(self.owl()).to_have_attribute('data-perch', 'low')

    def test_no_owl_on_the_error_pages(self):
        self.visit('/en/no-such-page/')
        self.page.evaluate('clio.ready')

        self.assertEqual(self.page.locator('[data-clio-owl]').count(), 0)

    @override_settings(CLIO_URL='')
    def test_no_owl_without_clio(self):
        self.visit(reverse_in('en', 'main:index'))

        self.assertEqual(self.page.locator('[data-clio-owl]').count(), 0)


def overlap(a, b):
    """Whether two Playwright boxes intersect."""
    return (
        a['x'] < b['x'] + b['width']
        and b['x'] < a['x'] + a['width']
        and a['y'] < b['y'] + b['height']
        and b['y'] < a['y'] + a['height']
    )


class ClioOneCharacterTests(ClioBrowserTestCase):
    """Story 16.5 (FR85, FR86, FR90, NFR27, NFR28): the owl and the chat are one character.

    docs/design/clio-owl-experience.md §4, §6-§10, §12 and §13, at the widths it measured. Playwright's Chromium draws
    no scrollbar, so the viewport's width is the page's width (W).
    """

    # W: (mode, scale), §3.2
    MODES = {1905: ('rail', '2'), 1425: ('rail', '2'), 1351: ('rail', '1'), 1265: ('fixed', '1'), 1009: ('fixed', '1')}
    HEIGHT = 900

    def owl(self):
        return self.page.locator('[data-clio-owl]')

    def panel(self):
        return self.page.locator('.clio__panel')

    def at_width(self, width, height=HEIGHT):
        self.page.set_viewport_size({'width': width, 'height': height})

    def visit_and_wait(self, path):
        self.visit(path)
        self.page.evaluate('clio.ready')
        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_have_attribute('data-animation', 'posada')

    def settled_box(self):
        box = self.owl().bounding_box()
        for _ in range(40):
            self.page.wait_for_timeout(50)
            previous, box = box, self.owl().bounding_box()
            if box == previous:
                return box
        self.fail('The owl never settled')

    def press_slash(self):
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')

    def record_events(self):
        self.page.evaluate(
            """() => {
                window.clioEvents = [];
                ['open', 'close', 'request', 'answer', 'error'].forEach(name => document.addEventListener(
                    'clio:' + name, event => window.clioEvents.push([name, event.detail.words ?? null])));
            }"""
        )

    def test_there_is_no_launcher_and_one_clio_element_per_page(self):
        for path in [
            reverse_in('en', 'main:index'),
            reverse_in('en', 'main:case-detail', slug='this-site'),
            reverse_in('en', 'blog:post-list'),
            reverse_in('es', 'main:cv'),
        ]:
            with self.subTest(path=path):
                self.visit_and_wait(path)
                expect(self.page.locator('.clio__launcher')).to_have_count(0)
                expect(self.page.locator('[data-clio-open]')).to_have_count(0)
                expect(self.owl()).to_have_count(1)

        # The error pages keep "Ask Clio" and have no owl: the scene is Clio
        self.visit('/en/no-such-page/')
        self.page.evaluate('clio.ready')
        expect(self.page.get_by_role('button', name='Ask Clio')).to_be_visible()
        expect(self.owl()).to_have_count(0)
        expect(self.page.locator('.clio__launcher')).to_have_count(0)

    def test_her_place_and_scale_follow_the_width(self):
        for width, (mode, scale) in self.MODES.items():
            with self.subTest(width=width):
                self.at_width(width)
                self.visit_and_wait(reverse_in('en', 'main:cases'))
                expect(self.owl()).to_have_attribute('data-mode', mode)
                expect(self.owl()).to_have_attribute('data-scale', scale)
                box = self.owl().bounding_box()
                self.assertEqual((box['x'], box['width'], box['height']), (16, 48 * int(scale), 64 * int(scale)))
                if mode == 'rail':
                    # The page's perch: high, under the header, beside the content and clear of it
                    header = self.page.locator('.site-header').bounding_box()
                    self.assertGreaterEqual(box['y'], header['y'] + header['height'])
                    content = self.page.evaluate(
                        """() => {
                            const container = document.querySelector('main .container');
                            return container.getBoundingClientRect().left
                                + parseFloat(getComputedStyle(container).paddingLeft);
                        }"""
                    )
                    self.assertLessEqual(box['x'] + box['width'] + 16, content)
                else:
                    self.assertEqual(box['y'] + box['height'], self.HEIGHT - 16)

        # A phone: small, bottom left, 8 px in
        self.at_width(375, 812)
        self.visit_and_wait(reverse_in('en', 'main:cv'))
        expect(self.owl()).to_have_attribute('data-mode', 'phone')
        box = self.owl().bounding_box()
        self.assertEqual((box['x'], box['y'] + box['height'], box['width']), (8, 812 - 8, 48))

    def test_a_resize_decides_again_without_a_flight(self):
        self.at_width(1905)
        self.visit_and_wait(reverse_in('en', 'main:cases'))
        expect(self.owl()).to_have_attribute('data-mode', 'rail')
        self.page.evaluate(
            """() => {
                window.owlAnimations = [];
                const owl = document.querySelector('[data-clio-owl]');
                new MutationObserver(() => window.owlAnimations.push(owl.dataset.animation))
                    .observe(owl, {attributes: true, attributeFilter: ['data-animation']});
            }"""
        )

        self.at_width(1009)

        expect(self.owl()).to_have_attribute('data-mode', 'fixed')
        expect(self.owl()).to_have_attribute('data-perch', 'low')
        box = self.owl().bounding_box()
        self.assertEqual((box['x'], box['y'] + box['height'], box['width']), (16, self.HEIGHT - 16, 48))
        self.assertNotIn('vuelo', self.page.evaluate('window.owlAnimations'))

    def test_without_a_content_column_she_takes_the_fixed_perch(self):
        self.at_width(1905)
        self.visit_and_wait(reverse_in('en', 'main:about'))

        self.page.evaluate(
            """() => {
                document.querySelectorAll('.container').forEach(element => element.classList.remove('container'));
                window.dispatchEvent(new Event('resize'));
            }"""
        )

        expect(self.owl()).to_have_attribute('data-mode', 'fixed')

    def test_the_panel_opens_by_her_and_she_perches_on_it(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.record_events()

        self.owl().click()

        expect(self.panel()).to_be_visible()
        # Her side, at the bottom: about has no main call to action
        expect(self.panel()).to_have_attribute('data-place', '1')
        panel = self.panel().bounding_box()
        self.assertEqual((panel['x'], panel['y'] + panel['height']), (16, self.HEIGHT - 16))
        # Room above it for her body at scale 2
        self.assertEqual(panel['height'], min(600, self.HEIGHT - 32 - 80))
        expect(self.owl()).to_have_attribute('data-perch', 'panel')
        box = self.settled_box()
        self.assertEqual((box['x'], box['y'], box['height']), (panel['x'] + 8, panel['y'] - 80, 82))
        self.wait_for_answer()
        self.assertEqual(self.page.evaluate('window.clioEvents'), [['open', None], ['request', None], ['answer', 1]])

        # The × closes it, and she flies back to her perch: the rail, beside the section being read
        self.page.locator('[data-clio-close]').click()
        expect(self.owl()).to_have_attribute('data-perch', 'rail')
        self.assertEqual(self.page.evaluate('window.clioEvents.at(-1)'), ['close', None])
        self.assertIsNone(self.page.evaluate('clio.panelRect()'))

    def test_the_panel_never_covers_the_main_call_to_action(self):
        pages = [
            reverse_in('en', 'main:index'),
            reverse_in('en', 'main:case-detail', slug='this-site'),
            reverse_in('en', 'main:cases'),
            reverse_in('en', 'main:cv'),
            reverse_in('en', 'main:contact'),
            reverse_in('en', 'blog:post-list'),
            '/en/no-such-page/',
        ]
        # The blog's is its newsletter's "Join Now", the CV's its "Download PDF": both only when there is one
        with override_settings(NEWSLETTER_ENABLED=True, OWNER_CV_PDF_URLS={'en': '/media/cv/cv-en.pdf', 'es': ''}):
            for width in self.MODES:
                for path in pages:
                    with self.subTest(width=width, path=path):
                        self.at_width(width)
                        self.visit(path)
                        self.page.evaluate('clio.ready')
                        cta = self.page.locator('[data-main-cta]')
                        expect(cta).to_have_count(1)
                        cta.evaluate('element => element.scrollIntoView({block: "center"})')
                        self.page.wait_for_timeout(50)

                        self.press_slash()

                        expect(self.panel()).to_be_visible()
                        self.page.wait_for_timeout(700)
                        target = cta.bounding_box()
                        self.assertFalse(overlap(self.panel().bounding_box(), target))
                        if self.owl().count():
                            self.assertFalse(overlap(self.owl().bounding_box(), target))
                        self.page.keyboard.press('Escape')

    def test_the_panel_moves_when_the_call_to_action_scrolls_under_it(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.page.evaluate('window.scrollTo(0, 2500)')
        self.page.wait_for_timeout(100)
        self.press_slash()
        expect(self.panel()).to_have_attribute('data-place', '1')

        # Back at the top, the hero's "Let's work together" is in view where the panel was
        self.page.mouse.move(700, 400)
        self.page.mouse.wheel(0, -2500)

        # The hero's left column rules out her side, top and bottom: the far side, at the bottom
        expect(self.panel()).to_have_attribute('data-place', '3')
        self.assertEqual(self.page.evaluate('window.scrollY'), 0)
        panel = self.panel().bounding_box()
        self.assertFalse(overlap(panel, self.page.locator('[data-main-cta]').bounding_box()))
        self.assertEqual((panel['x'] + panel['width'], panel['y'] + panel['height']), (1425 - 16, self.HEIGHT - 16))
        # She hops with it, and stays below the header and on the screen
        box = self.settled_box()
        self.assertAlmostEqual(box['x'], panel['x'] + 8, delta=1)
        self.assertAlmostEqual(box['y'], panel['y'] - 80, delta=1)
        header = self.page.locator('.site-header').bounding_box()
        self.assertGreaterEqual(box['y'], header['y'] + header['height'])
        self.assertGreaterEqual(box['y'], 0)

    def test_at_the_top_the_panel_leaves_room_for_her_under_the_header(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        # A main call to action low on her side: only the bottom of it is ruled out
        self.page.evaluate(
            """() => {
                const cta = document.createElement('a');
                cta.href = '#';
                cta.setAttribute('data-main-cta', '');
                cta.style.cssText = 'position: fixed; left: 100px; bottom: 20px; width: 200px; height: 40px;';
                document.body.append(cta);
            }"""
        )

        self.press_slash()

        expect(self.panel()).to_have_attribute('data-place', '2')
        panel = self.panel().bounding_box()
        header = self.page.locator('.site-header').bounding_box()
        header_bottom = header['y'] + header['height']
        self.assertEqual(panel['x'], 16)
        self.assertAlmostEqual(panel['y'], header_bottom + 12 + 80, delta=1)
        self.assertFalse(overlap(panel, self.page.locator('[data-main-cta]').bounding_box()))
        box = self.settled_box()
        self.assertAlmostEqual(box['y'], panel['y'] - 80, delta=1)
        self.assertGreaterEqual(box['y'], header_bottom)
        self.assertGreaterEqual(box['y'], 0)

    def test_without_scrollend_a_pause_in_the_scrolling_moves_the_panel(self):
        self.page.add_init_script('delete Window.prototype.onscrollend; delete window.onscrollend;')
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.assertFalse(self.page.evaluate('"onscrollend" in window'))
        self.page.evaluate('window.scrollTo(0, 2500)')
        self.page.wait_for_timeout(100)
        self.press_slash()
        expect(self.panel()).to_have_attribute('data-place', '1')

        self.page.mouse.move(700, 400)
        self.page.mouse.wheel(0, -2500)

        expect(self.panel()).not_to_have_attribute('data-place', '1')
        self.assertFalse(overlap(self.panel().bounding_box(), self.page.locator('[data-main-cta]').bounding_box()))

    def test_a_resize_to_another_scale_makes_room_for_her_again(self):
        height = 600
        self.at_width(1425, height)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.press_slash()
        expect(self.owl()).to_have_attribute('data-scale', '2')
        self.assertEqual(self.panel().bounding_box()['height'], min(600, height - 32 - 80))

        self.at_width(1351, height)

        expect(self.owl()).to_have_attribute('data-scale', '1')
        expect(self.panel()).to_have_js_property('offsetHeight', min(600, height - 32 - 40))
        panel = self.panel().bounding_box()
        box = self.settled_box()
        self.assertAlmostEqual(box['y'], panel['y'] - 40, delta=1)
        self.assertFalse(overlap(panel, self.page.locator('[data-main-cta]').bounding_box()))

    def test_on_a_touch_screen_she_takes_the_phone_perch(self):
        self.new_page(viewport={'width': 1024, 'height': 768}, has_touch=True, is_mobile=True)
        self.visit_and_wait(reverse_in('en', 'main:cases'))

        expect(self.owl()).to_have_attribute('data-mode', 'phone')
        expect(self.owl()).to_have_attribute('data-scale', '1')
        box = self.owl().bounding_box()
        self.assertEqual(box['x'], 8)

    def test_where_every_place_covers_the_call_to_action_the_panel_takes_the_far_side_at_the_bottom(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        # A main call to action over the whole window: no place qualifies (§8)
        self.page.evaluate(
            """() => {
                const cta = document.createElement('a');
                cta.href = '#';
                cta.setAttribute('data-main-cta', '');
                cta.style.cssText = 'position: fixed; inset: 0;';
                document.body.append(cta);
            }"""
        )

        self.press_slash()

        expect(self.panel()).to_have_attribute('data-place', '3')
        panel = self.panel().bounding_box()
        self.assertEqual((panel['x'] + panel['width'], panel['y'] + panel['height']), (1425 - 16, self.HEIGHT - 16))

    def test_the_error_pages_open_the_panel_on_the_far_side(self):
        self.at_width(1425)
        self.visit('/en/no-such-page/')
        ask = self.page.get_by_role('button', name='Ask Clio')
        expect(ask).to_have_attribute('aria-expanded', 'false')
        expect(ask).to_have_attribute('aria-keyshortcuts', '/ ?')

        ask.click()

        expect(self.panel()).to_be_visible()
        expect(ask).to_have_attribute('aria-expanded', 'true')
        panel = self.panel().bounding_box()
        self.assertEqual((panel['x'] + panel['width'], panel['y'] + panel['height']), (1425 - 16, self.HEIGHT - 16))
        # No owl to give the focus back to: it goes back to what opened the chat
        self.page.keyboard.press('Escape')
        expect(self.panel()).to_be_hidden()
        expect(ask).to_be_focused()

    def test_slash_and_question_mark_open_the_chat_and_its_field(self):
        self.visit_and_wait(reverse_in('en', 'main:contact'))
        input_ = self.page.locator('.clio__input')

        self.press_slash()
        expect(self.panel()).to_be_visible()
        expect(input_).to_be_focused()
        expect(self.owl()).to_have_attribute('aria-expanded', 'true')

        # Typed in the chat's field, not a shortcut
        self.page.keyboard.press('/')
        expect(input_).to_have_value('/')

        self.page.keyboard.press('Escape')
        expect(self.panel()).to_be_hidden()
        expect(self.owl()).to_be_focused()

        self.page.keyboard.press('?')
        expect(self.panel()).to_be_visible()
        expect(input_).to_be_focused()
        self.page.keyboard.press('Escape')

        # With a modifier, or in a field of the page, it is not a shortcut
        self.page.keyboard.press('Control+/')
        self.page.keyboard.press('Alt+/')
        expect(self.panel()).to_be_hidden()
        field = self.page.locator('#id_name, main input[type=text], main input:not([type=hidden])').first
        field.focus()
        self.page.keyboard.press('/')
        expect(self.panel()).to_be_hidden()
        expect(field).to_have_value('/')
        # Opening with the keyboard sends nothing
        self.assertEqual(self.clio.requests, [])

    def test_escape_in_a_field_of_the_page_leaves_the_chat_open(self):
        self.visit_and_wait(reverse_in('en', 'main:contact'))
        self.press_slash()
        expect(self.panel()).to_be_visible()
        field = self.page.locator('#form-name')

        # Typing in the contact form with the chat open: Escape is the field's, and the focus stays there
        field.focus()
        self.page.keyboard.type('Ada')
        self.page.keyboard.press('Escape')

        expect(self.panel()).to_be_visible()
        expect(field).to_be_focused()
        expect(field).to_have_value('Ada')

        # From the page itself, or from her, it still closes the chat
        self.page.evaluate('document.activeElement.blur()')
        self.page.keyboard.press('Escape')
        expect(self.panel()).to_be_hidden()
        expect(self.owl()).to_be_focused()
        self.owl().press('Enter')
        expect(self.panel()).to_be_visible()
        self.owl().focus()
        self.page.keyboard.press('Escape')
        expect(self.panel()).to_be_hidden()
        expect(self.owl()).to_be_focused()

    def test_a_shortcut_held_down_opens_the_chat_once_and_types_nothing(self):
        self.visit_and_wait(reverse_in('en', 'main:about'))
        input_ = self.page.locator('.clio__input')
        self.page.evaluate('document.activeElement && document.activeElement.blur()')

        # The browser repeats a key held down: every keydown after the first has event.repeat
        for _ in range(5):
            self.page.keyboard.down('/')
        self.page.keyboard.up('/')

        expect(self.panel()).to_be_visible()
        expect(input_).to_be_focused()
        expect(input_).to_have_value('')
        # Pressed again in the field, it is typed
        self.page.keyboard.press('/')
        expect(input_).to_have_value('/')
        self.assertEqual(self.clio.requests, [])

    def test_a_modal_dialog_keeps_the_keys(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        show_dialog = """() => {
            const dialog = document.createElement('dialog');
            dialog.textContent = 'A dialog';
            document.body.append(dialog);
            dialog.showModal();
        }"""
        self.page.evaluate(show_dialog)

        self.page.keyboard.press('/')

        expect(self.panel()).to_be_hidden()

        # With the chat open, Escape is the dialog's
        self.page.evaluate('document.querySelector("dialog").remove()')
        self.press_slash()
        expect(self.panel()).to_be_visible()
        self.page.evaluate(show_dialog)
        self.page.keyboard.press('Escape')

        expect(self.panel()).to_be_visible()

    def test_keyboard_only(self):
        """§13: Tab to the owl, Enter opens the panel, Escape closes it and gives her the focus, / opens the field."""
        self.visit_and_wait(reverse_in('en', 'main:about'))
        owl = self.owl()
        expect(owl).to_have_attribute('aria-keyshortcuts', '/ ?')
        expect(owl).to_have_attribute('aria-controls', 'clio-panel')
        expect(owl).to_have_attribute('aria-expanded', 'false')
        expect(owl).to_have_accessible_description(re.compile(r'^ask Clio\s+press /$'))

        for _ in range(200):
            self.page.keyboard.press('Tab')
            if self.page.evaluate('document.activeElement.matches("[data-clio-owl]")'):
                break
        expect(owl).to_be_focused()
        # The tooltip shows at once on keyboard focus
        expect(self.page.get_by_role('tooltip')).to_be_visible()
        self.page.keyboard.press('Enter')
        expect(self.panel()).to_be_visible()
        expect(owl).to_have_attribute('aria-expanded', 'true')
        self.wait_for_answer()

        self.page.keyboard.press('Escape')
        expect(self.panel()).to_be_hidden()
        expect(owl).to_be_focused()
        expect(owl).to_have_attribute('aria-expanded', 'false')
        # Back on her perch with the focus, her tooltip is by her, where she landed
        box = self.settled_box()
        tooltip = self.page.get_by_role('tooltip')
        expect(tooltip).to_be_visible()
        self.page.wait_for_timeout(500)
        expect(tooltip).to_be_visible()
        self.assertAlmostEqual(tooltip.bounding_box()['x'], box['x'], delta=1)
        # Escape with the focus on her dismisses it
        self.page.keyboard.press('Escape')
        expect(tooltip).to_be_hidden()
        expect(owl).to_be_focused()

        self.page.keyboard.press('/')
        expect(self.page.locator('.clio__input')).to_be_focused()

    def test_the_tooltip_names_the_shortcut(self):
        for language, lines in [('en', 'ask Clio press /'), ('es', 'pregúntale pulsa /')]:
            with self.subTest(language=language):
                self.at_width(1425)
                self.visit_and_wait(reverse_in(language, 'main:about'))
                tooltip = self.page.locator('[data-clio-owl-tooltip]')
                expect(tooltip).to_be_hidden()

                self.owl().hover()
                self.page.wait_for_timeout(200)
                expect(tooltip).to_be_hidden()
                expect(tooltip).to_be_visible()
                expect(tooltip).to_have_text(re.compile(r'^\s*' + lines.replace(' ', r'\s+') + r'\s*$'))
                # Above her, left-aligned with her, and in the margin: nothing under it
                box = tooltip.bounding_box()
                owl = self.owl().bounding_box()
                self.assertAlmostEqual(box['x'], owl['x'], delta=1)
                self.assertLessEqual(box['y'] + box['height'], owl['y'])
                self.assertLessEqual(box['x'] + box['width'], 145)

                self.page.mouse.move(700, 450)
                expect(tooltip).to_be_hidden()

    def test_the_ask_label_shows_until_the_first_interaction(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        label = self.page.locator('[data-clio-owl-label]')
        expect(label).to_be_visible()
        expect(label).to_have_text('> ask')
        # Under her feet, inside her cell
        box = label.bounding_box()
        owl = self.owl().bounding_box()
        self.assertGreaterEqual(box['y'], owl['y'] + 80)
        self.assertLessEqual(box['y'] + box['height'], owl['y'] + owl['height'])

        self.press_slash()
        expect(label).to_be_hidden()
        self.page.keyboard.press('Escape')
        expect(label).to_be_hidden()

        # Never again in the session
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.page.wait_for_timeout(100)
        expect(label).to_be_hidden()

    def test_no_label_for_a_visitor_remembered_more_than_once(self):
        self.visit(reverse_in('en', 'main:about'))
        record = {'conversationId': None, 'visits': 2, 'last': iso(datetime.now(UTC) - timedelta(minutes=5))}
        self.page.evaluate('record => localStorage.setItem("clio-memory", JSON.stringify(record))', record)
        self.page.evaluate('sessionStorage.clear()')

        self.visit_and_wait(reverse_in('en', 'main:about'))

        self.page.wait_for_timeout(100)
        expect(self.page.locator('[data-clio-owl-label]')).to_be_hidden()

    def test_without_session_storage_the_label_still_shows(self):
        self.page.add_init_script(
            'Object.defineProperty(window, "sessionStorage", {get() { throw new Error("refused"); }})'
        )

        self.visit_and_wait(reverse_in('en', 'main:about'))

        expect(self.page.locator('[data-clio-owl-label]')).to_be_visible()

    def test_the_chat_tells_the_owl_about_errors(self):
        self.clio.reply({'detail': 'Clio is unavailable right now.'}, status=503)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.record_events()

        self.press_slash()
        self.ask('Hi')

        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        self.assertEqual(self.page.evaluate('window.clioEvents'), [['open', None], ['request', None], ['error', None]])

    def test_say_in_log_is_a_line_of_clios_that_waits_for_the_next_question(self):
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.press_slash()

        self.assertEqual(self.clio_api('sayInLog', 'owl-cycle-2', 'nope'), ['That was a wing.', None])

        expect(self.page.locator('.clio__message--line')).to_have_text(['That was a wing.'])
        self.ask('Hi')
        self.wait_for_answer()
        self.assert_events(self.clio.requests[0]['events'], [('owl-cycle-2', '/en/about/')])

    def test_on_a_phone_the_panel_takes_the_screen_and_she_waits(self):
        self.at_width(375, 812)
        self.visit_and_wait(reverse_in('en', 'main:about'))

        self.owl().click()

        expect(self.panel()).to_be_visible()
        box = self.panel().bounding_box()
        self.assertEqual((box['x'], box['y'], box['width'], box['height']), (0, 0, 375, 812))
        expect(self.owl()).to_be_hidden()
        self.page.keyboard.press('Escape')
        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_be_focused()
        box = self.owl().bounding_box()
        self.assertEqual((box['x'], box['y'] + box['height']), (8, 812 - 8))

    def test_with_reduced_motion_she_appears_on_the_panel(self):
        self.new_page(color_scheme='dark', reduced_motion='reduce')
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate(
            """() => {
                window.owlAnimations = [];
                const owl = document.querySelector('[data-clio-owl]');
                new MutationObserver(() => window.owlAnimations.push(owl.dataset.animation))
                    .observe(owl, {attributes: true, attributeFilter: ['data-animation']});
            }"""
        )

        self.press_slash()

        panel = self.panel().bounding_box()
        box = self.owl().bounding_box()
        self.assertEqual((box['x'], box['y']), (panel['x'] + 8, panel['y'] - 80))
        self.page.keyboard.press('Escape')
        self.assertEqual(self.owl().bounding_box()['x'], 16)
        self.assertNotIn('vuelo', self.page.evaluate('window.owlAnimations'))


# The owl's states as she shows them, in data-animation, from now on (owlLog), and when, in ms (owlTimes)
RECORD_OWL = """() => {
    window.owlLog = [];
    window.owlTimes = [];
    if (window.owlRecorded) {
        return;
    }
    window.owlRecorded = true;
    const owl = document.querySelector('[data-clio-owl]');
    new MutationObserver(() => {
        window.owlLog.push(owl.dataset.animation);
        window.owlTimes.push([owl.dataset.animation, performance.now()]);
    }).observe(owl, {attributes: true, attributeFilter: ['data-animation']});
}"""

# §6: the first clickable element under her box (the pose down to her feet, and 8 px all round), or null
CLICKABLE_UNDER_HER = """() => {
    const owl = document.querySelector('[data-clio-owl]');
    const rect = owl.getBoundingClientRect();
    const scale = Number(owl.dataset.scale);
    const box = {left: rect.left - 8, top: rect.top - 8, right: rect.right + 8, bottom: rect.top + 41 * scale + 8};
    const clickable = 'a[href], button, input, select, textarea, summary, label, [role=button], [role=link], '
        + '[role=tab], [tabindex]:not([tabindex="-1"]), [contenteditable]';
    for (let y = box.top + 4; y < box.bottom; y += 8) {
        for (let x = box.left + 4; x < box.right; x += 8) {
            const first = document.elementsFromPoint(x, y)
                .find(element => !element.closest('[data-clio], [data-clio-owl], [data-clio-owl-tooltip]'));
            if (first && first.closest(clickable)) {
                return first.outerHTML.slice(0, 120);
            }
        }
    }
    return null;
}"""

# §4.2: the section of the home being read (the main > section holding the current stop), and where she should sit:
# beside the stop's top, or at the rail's top, between the rail's bounds. The reading line is 35 % down the view, and
# slides to its bottom over the last screen of scrolling.
READING = """() => {
    const owl = document.querySelector('[data-clio-owl]');
    const scale = Number(owl.dataset.scale);
    const elements = [];
    document.querySelectorAll('[data-clio-stop]').forEach(element => {
        elements.push(element);
        if (element.dataset.clioStop) {
            elements.push(...element.querySelectorAll(element.dataset.clioStop));
        }
    });
    const tops = elements.map(element => ({element, top: element.getBoundingClientRect().top}))
        .sort((a, b) => a.top - b.top);
    const stops = [];
    tops.forEach(stop => {
        if (!stops.length || stop.top - stops[stops.length - 1].top >= 24) {
            stops.push(stop);
        }
    });
    const left = document.documentElement.scrollHeight - innerHeight - scrollY;
    const line = innerHeight * 0.35 + Math.max(0, innerHeight * 0.65 - Math.max(0, left));
    const current = stops.filter(stop => stop.top <= line).pop() || null;
    const header = document.querySelector('.site-header').getBoundingClientRect().bottom;
    const top = Math.max(16, Math.round(header + 12));
    const bottom = innerHeight - 16 - 64 * scale;
    const wanted = Math.min(Math.max(current ? Math.round(current.top) : top, top), bottom);
    const section = current ? current.element.closest('main > section') : null;
    return {
        section: section ? (section.id || section.className) : null,
        stop: current ? stops.indexOf(current) : -1,
        wanted,
        y: owl.getBoundingClientRect().top,
    };
}"""


class ClioReactsTests(ClioBrowserTestCase):
    """Story 16.6 (FR87, NFR27, NFR28): the owl reacts to the visitor.

    docs/design/clio-owl-experience.md §4.2, §4.3, §5, §6, §10 and §11.3, with the checks of its §13. The new sprites
    are not in the sheet yet: data-animation names her state, and the sheet's stand-ins play (§11.3).
    """

    HEIGHT = 900
    FLIGHT = ('despegue', 'vuelo', 'aterrizaje')

    def owl(self):
        return self.page.locator('[data-clio-owl]')

    def panel(self):
        return self.page.locator('.clio__panel')

    def at_width(self, width, height=HEIGHT):
        self.page.set_viewport_size({'width': width, 'height': height})

    def visit_and_wait(self, path):
        self.visit(path)
        self.page.evaluate('clio.ready')
        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        self.page.evaluate(RECORD_OWL)

    def shown(self):
        return self.page.evaluate('window.owlLog')

    def time_between(self, first, then):
        """The ms from the first time she showed first to the first time after it she showed then."""
        times = self.page.evaluate('window.owlTimes')
        start = next(at for name, at in times if name == first)
        return next(at for name, at in times if name == then and at >= start) - start

    def frame(self):
        return (
            self.owl()
            .locator('.clio-sprite__frame')
            .evaluate('f => [f.style.getPropertyValue("--x"), f.style.getPropertyValue("--y")]')
        )

    def sheet_frame(self, name):
        return self.page.evaluate(
            'name => { const f = document.querySelector("[data-clio-owl]").clioSprite.frames[name]; '
            'return [String(f.x), String(f.y)]; }',
            name,
        )

    def settle(self):
        """Waits for a scroll stop and any flight it starts (at most 700 ms), until she stays put."""
        self.page.wait_for_timeout(250)
        box = self.owl().bounding_box()
        for _ in range(40):
            self.page.wait_for_timeout(60)
            previous, box = box, self.owl().bounding_box()
            if box == previous and self.owl().get_attribute('data-animation') not in self.FLIGHT:
                return box
        self.fail('The owl never settled')

    def scroll_through(self, step):
        """Scrolls the page from top to bottom, step px at a time, stopping after each; yields after each stop."""
        bottom = self.page.evaluate('document.documentElement.scrollHeight - innerHeight')
        position = 0
        while True:
            yield self.settle()
            if position >= bottom:
                return
            position = min(bottom, position + step)
            self.page.evaluate('y => window.scrollTo(0, y)', position)

    def scroll_by_sections(self):
        """Scrolls the home from top to bottom, stopping as each section's top comes to 30 % or 15 % down the view
        (in turn, as a reader's scrolling would), and at the bottom; yields after each stop."""
        tops = self.page.evaluate(
            '[...document.querySelectorAll("main > section")].map(s => s.getBoundingClientRect().top + scrollY)'
        )
        bottom = self.page.evaluate('document.documentElement.scrollHeight - innerHeight')
        yield self.settle()
        for index, top in enumerate(tops[1:]):
            offset = self.HEIGHT * (0.3 - 0.15 * (index % 2))
            self.page.evaluate('y => window.scrollTo(0, y)', min(bottom, top - offset))
            yield self.settle()
        self.page.evaluate('y => window.scrollTo(0, y)', bottom)
        yield self.settle()

    def test_on_the_rail_she_follows_the_sections_of_the_home(self):
        for width, scale in [(1905, 2), (1425, 2), (1351, 1)]:
            with self.subTest(width=width):
                self.at_width(width)
                self.visit_and_wait(reverse_in('en', 'main:index'))
                expect(self.owl()).to_have_attribute('data-mode', 'rail')
                expect(self.owl()).to_have_attribute('data-scale', str(scale))
                sections = self.page.evaluate(
                    '[...document.querySelectorAll("main > section")].map(s => s.id || s.className)'
                )

                visited = []
                stop = None
                for _ in self.scroll_by_sections():
                    reading = self.page.evaluate(READING)
                    expect(self.owl()).to_have_attribute('data-perch', 'rail')
                    # At a new stop she is beside it, or as near as the collision rule lets her: within one owl
                    # height; within a stop she stays where she was
                    if reading['stop'] != stop:
                        self.assertLessEqual(abs(reading['y'] - reading['wanted']), 64 * scale, reading)
                    stop = reading['stop']
                    self.assertIsNone(self.page.evaluate(CLICKABLE_UNDER_HER), reading)
                    if not visited or visited[-1] != reading['section']:
                        visited.append(reading['section'])

                # Beside every section, flying at least once per change of section
                self.assertEqual(visited, sections)
                self.assertGreaterEqual(self.shown().count('despegue'), len(sections) - 1)
                self.assertNotIn(None, self.shown())

    def stop_at(self, element):
        """Scrolls the element's top to 30 % down the view, just above the reading line, and waits for her; returns its
        top and hers, in the view."""
        element.evaluate(
            '(element, height) => window.scrollTo(0, scrollY + element.getBoundingClientRect().top - height * 0.3)',
            self.HEIGHT,
        )
        box = self.settle()
        return element.evaluate('element => element.getBoundingClientRect().top'), box['y']

    def test_on_the_rail_she_stops_at_headings_case_cards_and_sections(self):
        paragraphs = '\n\n'.join(['A paragraph of the post, long enough to take a line or two of the page.'] * 12)
        post = create_post(
            'Rail stops', body_en='\n\n'.join(f'## Part {n}\n\n{paragraphs}' for n in (1, 2, 3)), slug='rail-stops'
        )
        self.at_width(1425)
        pages = [
            # The body's h2s, marked by data-clio-stop="h2"
            (reverse_in('en', 'blog:post-detail', slug=post.slug), '.post__content h2', [0, 1]),
            # A row of case cards, marked by data-clio-stop=".case-card"
            (reverse_in('en', 'main:index'), '#cases .case-card', [0]),
            # Nothing marked: the generic stops, main > section and main h2
            (reverse_in('en', 'main:about'), 'main h2', [0, 1]),
        ]
        for path, selector, indexes in pages:
            with self.subTest(path=path):
                self.visit_and_wait(path)
                expect(self.owl()).to_have_attribute('data-perch', 'rail')
                for index in indexes:
                    top, y = self.stop_at(self.page.locator(selector).nth(index))
                    self.assertLessEqual(abs(y - top), 64 * 2, (selector, index))

    def test_a_flight_takes_off_flies_and_lands_in_its_time(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        start = self.owl().bounding_box()['y']

        self.page.evaluate('document.getElementById("how-i-work").scrollIntoView()')

        # Each step is in the log below: polling alone could miss the 90 ms takeoff
        expect(self.owl()).not_to_have_attribute('data-animation', 'posada')
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        # 250 ms + 0.5 ms per px, at most 700 ms; the stand-in for the new sprites flaps
        duration = self.owl().evaluate('owl => getComputedStyle(owl).transitionDuration').split(', ')
        distance = abs(self.settle()['y'] - start)
        expected = round(min(700, 250 + 0.5 * distance)) / 1000
        self.assertAlmostEqual(float(duration[0].rstrip('s')), expected, delta=0.01)
        self.assertEqual(self.shown()[:4], ['despegue', 'vuelo', 'aterrizaje', 'posada'])

    def test_within_a_section_she_stays(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.page.evaluate('document.getElementById("how-i-work").scrollIntoView()')
        box = self.settle()
        self.page.evaluate(RECORD_OWL)

        self.page.evaluate('window.scrollBy(0, 120)')

        self.assertEqual(self.settle(), box)
        self.assertEqual(self.shown(), [])

    def test_with_no_free_place_on_the_rail_she_stays(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        before = self.owl().bounding_box()
        # A link over the whole margin: nowhere on the rail is free
        self.page.evaluate(
            """() => {
                const link = document.createElement('a');
                link.href = '#';
                link.style.cssText = 'position: fixed; left: 0; top: 0; width: 140px; height: 100vh; z-index: 1;';
                document.body.append(link);
            }"""
        )

        self.page.evaluate('document.getElementById("services").scrollIntoView()')
        self.settle()

        self.assertNotIn('despegue', self.shown())
        # Where she was is taken too: she steps off the left edge until a place is free
        expect(self.owl()).to_have_attribute('data-ducked', '')
        self.assertLess(self.owl().bounding_box()['x'] + self.owl().bounding_box()['width'], 1)
        self.assertEqual(self.owl().bounding_box()['y'], before['y'])
        self.page.evaluate('document.querySelector("body > a:last-of-type").remove()')
        self.page.evaluate('window.scrollBy(0, -400)')
        self.settle()
        expect(self.owl()).not_to_have_attribute('data-ducked', '')

    def test_on_the_fixed_and_phone_perches_she_never_follows_the_sections(self):
        for width, height in [(1265, self.HEIGHT), (375, 812)]:
            with self.subTest(width=width):
                self.at_width(width, height)
                self.visit_and_wait(reverse_in('en', 'main:index'))
                for _ in self.scroll_through(400):
                    expect(self.owl()).to_have_attribute('data-perch', 'low')
                self.assertFalse(set(self.FLIGHT) & set(self.shown()))

    def test_with_reduced_motion_she_never_moves_and_no_loop_runs(self):
        self.new_page(color_scheme='dark', reduced_motion='reduce')
        self.at_width(1905)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        box = self.owl().bounding_box()
        self.assertEqual(self.owl().evaluate('owl => getComputedStyle(owl).transitionDuration'), '0s')

        for _ in self.scroll_through(400):
            self.assertEqual(self.owl().bounding_box(), box)
        self.assertFalse(set(self.FLIGHT) & set(self.shown()))

        # Thinking is one frame, which never changes
        self.page.evaluate('window.scrollTo(0, 0)')
        self.clio.hold_questions = True
        self.page.keyboard.press('/')
        self.page.locator('.clio__input').fill('Hi')
        self.page.locator('.clio__input').press('Enter')
        expect(self.owl()).to_have_attribute('data-animation', 'pensar')
        frame = self.frame()
        self.page.wait_for_timeout(1500)
        self.assertEqual(self.frame(), frame)
        self.assertEqual(self.owl().evaluate('owl => getComputedStyle(owl).transitionDuration'), '0s')
        self.clio.release_questions()

    def scroll_to_a_free_perch(self):
        """Scrolls down until nothing clickable is under her perch, so she is in view; returns the scroll."""
        for _ in range(60):
            self.page.wait_for_timeout(150)
            if self.owl().get_attribute('data-ducked') is None:
                return self.page.evaluate('scrollY')
            self.page.evaluate('window.scrollBy(0, 40)')
        self.fail('No free place for her perch')

    def put_a_link_on_the_page(self, top):
        """A link at the left of the page, top px from the top of the document."""
        self.page.evaluate(
            """top => {
                const link = document.createElement('a');
                link.href = '#';
                link.textContent = 'a link';
                link.id = 'passing-link';
                link.style.cssText = `position: absolute; left: 0; top: ${top}px; width: 120px; height: 30px;`;
                document.body.append(link);
            }""",
            top,
        )

    def test_on_the_fixed_and_phone_perches_she_ducks_under_a_link(self):
        for width, height, reduced in [(1265, self.HEIGHT, False), (375, 812, False), (375, 812, True)]:
            with self.subTest(width=width, reduced_motion=reduced):
                self.new_page(color_scheme='dark', reduced_motion='reduce' if reduced else 'no-preference')
                self.at_width(width, height)
                self.visit_and_wait(reverse_in('en', 'main:about'))
                free = self.scroll_to_a_free_perch()
                perch = self.owl().bounding_box()['y']
                transition = self.owl().evaluate('owl => getComputedStyle(owl).transitionDuration')
                # Just below her perch: a pixel of scrolling brings it under her
                self.put_a_link_on_the_page(free + perch + 41 + 8)

                # The link passes under her perch: out of the view, below it, in 150 ms or at once
                self.page.evaluate('y => window.scrollTo(0, y)', free + 16)
                expect(self.owl()).to_have_attribute('data-ducked', '')
                self.page.wait_for_timeout(200)
                self.assertGreaterEqual(self.owl().bounding_box()['y'], height)
                if reduced:
                    self.assertEqual(transition, '0s')
                else:
                    self.assertIn('0.15s', transition)

                # Clear again: back
                self.page.evaluate('y => window.scrollTo(0, y)', free)
                expect(self.owl()).not_to_have_attribute('data-ducked', '')
                self.page.wait_for_timeout(200)
                self.assertEqual(self.owl().bounding_box()['y'], perch)

    def test_on_a_phone_she_ducks_by_the_footer(self):
        # At any page height (fonts change it): a footer link that really comes under her §6 box, scrolled as far as
        # the page goes. Her box is her perch's: offsetLeft and offsetTop ignore the duck's transform (with other fonts
        # the hero's links can be under her corner at the top of the page, and she starts ducked). The link's middle
        # goes to the box's middle, and it must overlap the box by 8 px both ways, so the owl's 8 px sampling meets it.
        under_her = """() => {
            const owl = document.querySelector('[data-clio-owl]');
            const scale = Number(owl.dataset.scale);
            const box = {left: owl.offsetLeft - 8, top: owl.offsetTop - 8, right: owl.offsetLeft + 48 * scale + 8,
                bottom: owl.offsetTop + 41 * scale + 8};
            const middle = (box.top + box.bottom) / 2;
            const most = document.documentElement.scrollHeight - innerHeight;
            for (const link of document.querySelectorAll('.site-footer a[href]')) {
                const rect = link.getBoundingClientRect();
                window.scrollTo(0, Math.min(most, Math.max(0, rect.top + rect.height / 2 + scrollY - middle)));
                const at = link.getBoundingClientRect();
                if (Math.min(at.right, box.right) - Math.max(at.left, box.left) >= 8
                    && Math.min(at.bottom, box.bottom) - Math.max(at.top, box.top) >= 8) {
                    return true;
                }
            }
            return false;
        }"""
        for height in [812, 700, 640]:
            with self.subTest(height=height):
                self.at_width(375, height)
                self.visit_and_wait(reverse_in('en', 'main:index'))

                self.assertTrue(self.page.evaluate(under_her))

                self.page.wait_for_function(
                    'height => document.querySelector("[data-clio-owl]").getBoundingClientRect().top >= height',
                    arg=height,
                )
                # Still ducked once the scroll has settled
                self.page.wait_for_timeout(400)
                expect(self.owl()).to_have_attribute('data-ducked', '')
                self.assertGreaterEqual(self.owl().bounding_box()['y'], height)
                # The keyboard's focus brings her back into view
                self.owl().focus()
                expect(self.owl()).not_to_have_attribute('data-ducked', '')

    def test_she_looks_toward_a_case_card_and_back(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        card = self.page.locator('.case-card').first
        card.scroll_into_view_if_needed()
        self.settle()
        self.page.evaluate(RECORD_OWL)

        box = card.bounding_box()
        self.page.mouse.move(box['x'] + box['width'] / 2, box['y'] + 10)

        # A card on her right: she looks right, and after 3 s at most she is back, though it is still pointed at
        expect(self.owl()).to_have_attribute('data-animation', 'mira-derecha')
        self.page.wait_for_timeout(3500)
        self.assertEqual(self.shown(), ['mira-derecha', 'mira-vuelta', 'posada'])
        self.assertLessEqual(self.time_between('mira-derecha', 'posada'), 3300)

        # Left, she is back 300 ms later
        self.page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] + 400)
        self.page.mouse.move(box['x'] + box['width'] / 2, box['y'] + 10)
        expect(self.owl()).to_have_attribute('data-animation', 'mira-derecha')
        self.page.mouse.move(5, 5)
        expect(self.owl()).to_have_attribute('data-animation', 'posada', timeout=800)

    def test_she_looks_toward_what_the_keyboard_focuses(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))

        self.page.keyboard.press('Tab')

        expect(self.owl()).to_have_attribute('data-animation', re.compile(r'^mira-(derecha|izquierda)$'))

    def test_on_a_phone_the_pointer_is_not_looked_at_but_the_focus_is(self):
        self.at_width(375, 812)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.scroll_to_a_free_perch()
        self.page.evaluate(RECORD_OWL)

        self.page.locator('.site-header a[href]').first.hover()
        self.page.wait_for_timeout(400)
        self.assertEqual(self.shown(), [])

        self.page.keyboard.press('Tab')
        expect(self.owl()).to_have_attribute('data-animation', re.compile(r'^mira-'))

    def read_block(self, block):
        """Puts the block 30 % down the view, just above the reading line (35 %)."""
        block.evaluate(
            '(element, height) => window.scrollTo(0, scrollY + element.getBoundingClientRect().top - height * 0.3)',
            self.HEIGHT,
        )

    def test_reading_a_case_for_ten_seconds_tilts_her_head_once_a_minute(self):
        self.page.clock.install()
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:case-detail', slug='this-site'))
        blocks = self.page.locator('.case-block')
        self.read_block(blocks.nth(0))
        self.settle()
        self.page.evaluate(RECORD_OWL)

        self.page.clock.run_for(9000)
        self.assertEqual(self.shown(), [])
        self.page.clock.run_for(1500)
        self.assertEqual(self.shown()[0], 'curiosa')
        # The stand-in: posada, then the tilted head
        expect(self.owl()).to_have_attribute('data-animation', 'posada')

        # Another block 10 s: not again within the minute
        self.read_block(blocks.nth(1))
        self.settle()
        self.page.clock.run_for(15000)
        self.assertEqual(self.shown().count('curiosa'), 1)
        # After the minute, 10 s more on that block (it was not tilted at): again
        self.page.clock.run_for(40000)
        self.page.evaluate('window.scrollBy(0, 50)')
        self.settle()
        self.page.clock.run_for(11000)
        self.assertEqual(self.shown().count('curiosa'), 2)
        # But never twice for the same block
        self.read_block(blocks.nth(0))
        self.settle()
        self.page.clock.run_for(75000)
        self.assertEqual(self.shown().count('curiosa'), 2)

    def test_after_a_minute_without_input_she_sleeps_and_wakes_on_a_move(self):
        self.page.clock.install()
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        ahuecada = self.sheet_frame('ahuecada')

        self.page.clock.run_for(59000)
        self.assertEqual(self.shown(), [])
        self.page.clock.run_for(2000)
        expect(self.owl()).to_have_attribute('data-animation', 'dormida')
        self.assertEqual(self.shown(), ['dormirse', 'dormida'])
        # The stand-in until "dormida" is drawn: her fluffed-up frame
        self.assertEqual(self.frame(), ahuecada)

        self.page.mouse.move(700, 450)
        self.page.mouse.move(710, 460)

        expect(self.owl()).to_have_attribute('data-animation', 'despertar')
        self.page.clock.run_for(500)
        expect(self.owl()).to_have_attribute('data-animation', 'posada')

    def test_a_tab_hidden_for_a_minute_comes_back_with_her_asleep(self):
        self.page.clock.install()
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        visibility = """state => {
            Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => state});
            Object.defineProperty(document, 'hidden', {configurable: true, get: () => state === 'hidden'});
            document.dispatchEvent(new Event('visibilitychange'));
        }"""

        self.page.evaluate(visibility, 'hidden')
        self.page.clock.run_for(61000)
        self.page.evaluate(visibility, 'visible')

        # Asleep at once: nobody saw her fall asleep
        expect(self.owl()).to_have_attribute('data-animation', 'dormida')
        self.assertNotIn('dormirse', self.shown())

    def test_with_the_chat_open_she_does_not_sleep(self):
        self.page.clock.install()
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        expect(self.panel()).to_be_visible()
        self.settle()
        self.page.evaluate(RECORD_OWL)

        self.page.clock.run_for(130000)

        self.assertNotIn('dormida', self.shown())

    def test_she_thinks_then_writes_and_never_rests_in_between(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        self.settle()
        self.page.evaluate(RECORD_OWL)
        self.clio.hold_questions = True
        self.clio.reply(answer(' '.join(['word'] * 25)))

        self.page.locator('.clio__input').fill('Hi')
        self.page.locator('.clio__input').press('Enter')

        expect(self.owl()).to_have_attribute('data-animation', 'pensar')
        # The stand-in until "pensar" is drawn: her tilted head
        self.assertEqual(self.frame(), self.sheet_frame('ladeada'))
        self.page.wait_for_timeout(300)
        self.clio.release_questions()
        expect(self.owl()).to_have_attribute('data-animation', 'escribir')
        self.assertEqual(self.frame(), self.sheet_frame('ala'))
        # 25 words: 2 s of writing
        self.page.wait_for_timeout(2500)
        self.assertEqual(self.shown(), ['pensar', 'escribir', 'posada'])
        self.assertAlmostEqual(self.time_between('escribir', 'posada'), 2000, delta=150)

    def test_typing_ends_her_writing(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        self.clio.reply(answer(' '.join(['word'] * 50)))
        self.page.locator('.clio__input').fill('Hi')
        self.page.locator('.clio__input').press('Enter')
        expect(self.owl()).to_have_attribute('data-animation', 'escribir')

        self.page.keyboard.type('A')

        expect(self.owl()).to_have_attribute('data-animation', 'posada', timeout=500)

    def test_an_error_tilts_her_head(self):
        self.clio.reply({'detail': 'Clio is unavailable right now.'}, status=503)
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        self.settle()
        self.page.evaluate(RECORD_OWL)

        self.page.locator('.clio__input').fill('Hi')
        self.page.locator('.clio__input').press('Enter')

        expect(self.owl()).to_have_attribute('data-animation', 'posada', timeout=2500)
        self.assertEqual(self.shown()[:2], ['pensar', 'curiosa'])

    def send_to_sleep(self):
        self.page.locator('[data-clio-menu-button]').click()
        self.page.locator('#clio-menu').get_by_role('button', name='Send Clio to sleep').click()

    def test_send_clio_to_sleep_for_the_session(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        expect(self.page.locator('#clio-sleep-note')).to_have_text('Until you close this tab')

        self.send_to_sleep()

        expect(self.panel()).to_be_hidden()
        expect(self.owl()).to_be_hidden()
        # The focus goes to the page, not to the body, and no opener announces a shortcut
        expect(self.page.locator('main#content')).to_be_focused()
        self.assertIsNone(self.owl().get_attribute('aria-keyshortcuts'))
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-asleep")'), '1')
        self.assertIsNone(self.page.evaluate('localStorage.getItem("clio-asleep")'))
        # The shortcuts sleep too: nothing opens and nothing is typed anywhere
        for key in ['/', '?']:
            self.page.evaluate('document.activeElement && document.activeElement.blur()')
            self.page.keyboard.press(key)
            expect(self.panel()).to_be_hidden()
            expect(self.page.locator('.clio__input')).to_have_value('')
        self.assertEqual(self.clio_api('balloon', 'example-quiet'), [None])

        # The next page of the session: no owl, no shortcuts
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.ready')
        expect(self.page.locator('[data-clio]')).to_have_attribute('data-started', '')
        self.page.wait_for_timeout(200)
        expect(self.owl()).to_be_hidden()
        self.assertIsNone(self.owl().get_attribute('aria-keyshortcuts'))
        self.page.keyboard.press('/')
        expect(self.panel()).to_be_hidden()
        # The error pages' "Ask Clio" still opens the chat, and announces no shortcut
        self.visit('/en/no-such-page/')
        ask = self.page.get_by_role('button', name='Ask Clio')
        expect(ask).to_be_visible()
        self.assertIsNone(ask.get_attribute('aria-keyshortcuts'))
        ask.click()
        expect(self.panel()).to_be_visible()

        # A new session (a new tab) brings her back
        self.new_page(color_scheme='dark')
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))

    def test_back_from_the_history_after_sleep_elsewhere_she_stays_hidden(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))

        # Sent to sleep on another page of the tab, then back here from the history's cache
        self.page.evaluate(
            '() => { sessionStorage.setItem("clio-asleep", "1"); '
            'window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true})); }'
        )

        expect(self.owl()).to_be_hidden()
        self.assertIsNone(self.owl().get_attribute('aria-keyshortcuts'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        expect(self.panel()).to_be_hidden()

    def test_send_clio_to_sleep_is_translated(self):
        self.visit_and_wait(reverse_in('es', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        self.page.locator('[data-clio-menu-button]').click()

        expect(self.page.locator('#clio-menu').get_by_role('button', name='Mandar a Clio a dormir')).to_be_visible()
        expect(self.page.locator('#clio-sleep-note')).to_have_text('Hasta que cierres la pestaña')

    def test_without_session_storage_she_sleeps_for_this_page(self):
        self.page.add_init_script(
            'Object.defineProperty(window, "sessionStorage", {get() { throw new Error("refused"); }})'
        )
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')

        self.send_to_sleep()

        expect(self.owl()).to_be_hidden()
        self.page.keyboard.press('/')
        expect(self.panel()).to_be_hidden()
        self.visit_and_wait(reverse_in('en', 'main:index'))

    # Follow-ups after the review of story 16.6 (docs/design/clio-owl-experience.md §14)

    def test_she_falls_asleep_again_after_waking(self):
        self.page.clock.install()
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))

        for cycle in (1, 2):
            with self.subTest(cycle=cycle):
                self.page.clock.run_for(61000)
                expect(self.owl()).to_have_attribute('data-animation', 'dormida')
                self.page.mouse.move(700, 450 + cycle)
                self.page.mouse.move(710, 460 + cycle)
                expect(self.owl()).to_have_attribute('data-animation', 'despertar')
                self.page.clock.run_for(500)
                expect(self.owl()).to_have_attribute('data-animation', 'posada')

    def test_a_scroll_stop_during_a_flight_is_followed_once_she_lands(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        sections = self.page.evaluate('[...document.querySelectorAll("main > section")].map(s => s.id || s.className)')

        # Two stops 200 ms apart: the second comes while she still flies to the first (at least 250 ms). The first
        # section's top at 30 % of the view, the second's at 10 %, so the two places beside them are 180 px apart
        self.page.evaluate(
            """async height => {
                const sections = document.querySelectorAll('main > section');
                const to = (section, at) => window.scrollTo(
                    0, scrollY + section.getBoundingClientRect().top - height * at);
                to(sections[1], 0.3);
                await new Promise(resolve => setTimeout(resolve, 200));
                to(sections[3], 0.1);
            }""",
            self.HEIGHT,
        )
        self.settle()

        reading = self.page.evaluate(READING)
        self.assertEqual(reading['section'], sections[3])
        self.assertLessEqual(abs(reading['y'] - reading['wanted']), 64 * 2, reading)

    def cover_the_margin(self):
        """A link over the whole left margin: nowhere on the rail is free."""
        self.page.evaluate(
            """() => {
                const link = document.createElement('a');
                link.href = '#';
                link.id = 'margin-link';
                link.style.cssText = 'position: fixed; left: 0; top: 0; width: 140px; height: 100vh; z-index: 1;';
                document.body.append(link);
            }"""
        )

    def test_on_the_rail_a_place_taken_while_she_had_the_focus_is_left_on_blur(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.settle()
        self.owl().focus()
        self.cover_the_margin()
        expect(self.owl()).not_to_have_attribute('data-ducked', '')

        self.page.evaluate('document.activeElement.blur()')

        expect(self.owl()).to_have_attribute('data-ducked', '')

    def test_a_window_only_shorter_ducks_her_under_a_link(self):
        self.at_width(1265)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        expect(self.owl()).to_have_attribute('data-mode', 'fixed')
        free = self.scroll_to_a_free_perch()
        perch = self.owl().bounding_box()['y']
        # 100 px above her: clear of her box until the window loses 100 px of height and her perch rises with its bottom
        self.put_a_link_on_the_page(free + perch - 100)
        self.page.wait_for_timeout(300)
        expect(self.owl()).not_to_have_attribute('data-ducked', '')

        self.at_width(1265, self.HEIGHT - 100)

        expect(self.owl()).to_have_attribute('data-ducked', '')

    def test_sent_to_sleep_on_the_panel_she_goes_at_once(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        expect(self.owl()).to_have_attribute('data-perch', 'panel')
        self.settle()

        # Hidden in the same moment as the panel closes, not after "dormirse" over the page
        hidden = self.page.evaluate(
            """() => {
                document.querySelector('[data-clio-sleep]').click();
                const owl = document.querySelector('[data-clio-owl]');
                return [owl.hidden, document.querySelector('.clio__panel').hidden];
            }"""
        )

        self.assertEqual(hidden, [True, True])

    def test_a_turn_already_on_its_way_when_she_starts_makes_her_think(self):
        # Her script arrives late, after the chat sent a turn (a restored panel's returning-visitor turn, say)
        held = []
        self.page.route('**/js/clio-owl.js', lambda route: held.append(route))
        self.clio.hold_questions = True
        self.at_width(1425)
        self.page.goto(self.live_server_url + reverse_in('en', 'main:about'), wait_until='commit')
        expect(self.page.locator('[data-clio]')).to_have_attribute('data-started', '')
        self.page.evaluate('clio.trigger("owl-first-click")')
        expect(self.page.locator('.clio__log')).to_have_attribute('aria-busy', 'true')
        self.assertTrue(self.page.evaluate('clio.busy()'))
        self.assertEqual(len(held), 1)

        held[0].continue_()

        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_have_attribute('data-animation', 'pensar')
        self.clio.release_questions()
        expect(self.owl()).to_have_attribute('data-animation', 'escribir')

    def test_the_rails_search_measures_the_text_once(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        self.settle()
        # Text being read over the whole margin: every place on the rail in the middle of the view is taken
        self.page.evaluate(
            """() => {
                const cover = document.createElement('p');
                cover.textContent = 'Words being read. '.repeat(400);
                cover.style.cssText = 'position: fixed; left: 0; top: 0; width: 140px; height: 100vh; z-index: 1;'
                    + 'margin: 0; overflow: hidden;';
                document.body.append(cover);
                window.measured = 0;
                const measure = Range.prototype.getClientRects;
                Range.prototype.getClientRects = function () {
                    window.measured += 1;
                    return measure.call(this);
                };
            }"""
        )

        # A scroll stop with another section's top in the middle of the view: her search for a place beside it tries
        # all 33 places within one owl height, each over the text
        self.stop_at(self.page.locator('main > section').nth(2))

        self.assertNotIn('despegue', self.shown())
        # Once per search (and per check of a single box), not once per place tried
        self.assertLessEqual(self.page.evaluate('window.measured'), 8)

    def test_on_the_rail_never_over_the_text_being_read(self):
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:index'))
        # A pull quote in the margin, in the middle of the view, where she would otherwise sit at some stops
        self.page.evaluate(
            """() => {
                const quote = document.createElement('p');
                quote.id = 'margin-quote';
                quote.textContent = 'Words being read in the margin. '.repeat(12);
                quote.style.cssText = 'position: fixed; left: 0; top: 30vh; width: 140px; height: 40vh; z-index: 1;'
                    + 'margin: 0; overflow: hidden;';
                document.body.append(quote);
            }"""
        )
        text_under_her = """() => {
            const owl = document.querySelector('[data-clio-owl]');
            if (owl.hasAttribute('data-ducked')) {
                return false;
            }
            const rect = owl.getBoundingClientRect();
            const scale = Number(owl.dataset.scale);
            const box = {left: rect.left - 8, top: rect.top - 8, right: rect.right + 8,
                bottom: rect.top + 41 * scale + 8};
            const range = document.createRange();
            range.selectNodeContents(document.getElementById('margin-quote'));
            // Over a line by more than the rule's 8 px grid can miss
            return [...range.getClientRects()].some(line => line.top >= innerHeight * 0.25
                && line.bottom <= innerHeight * 0.75 && line.left < box.right && box.left < line.right
                && Math.min(line.bottom, box.bottom) - Math.max(line.top, box.top) >= 8);
        }"""

        for _ in self.scroll_by_sections():
            self.assertFalse(self.page.evaluate(text_under_her), self.page.evaluate(READING))

    def test_on_a_phone_she_is_at_scale_one_on_the_eight_pixel_perch(self):
        self.at_width(375, 812)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.scroll_to_a_free_perch()
        self.page.wait_for_timeout(200)

        expect(self.owl()).to_have_attribute('data-mode', 'phone')
        expect(self.owl()).to_have_attribute('data-scale', '1')
        box = self.owl().bounding_box()
        self.assertEqual((box['x'], box['y'] + box['height'], box['width']), (8, 812 - 8, 48))

    def test_after_a_429_she_writes_the_notice(self):
        self.clio.reply(answer('Too many questions: wait a minute.', reason='rate_limited'), 429, {'Retry-After': '60'})
        self.at_width(1425)
        self.visit_and_wait(reverse_in('en', 'main:about'))
        self.page.evaluate('document.activeElement && document.activeElement.blur()')
        self.page.keyboard.press('/')
        self.settle()
        self.page.evaluate(RECORD_OWL)

        self.page.locator('.clio__input').fill('Hi')
        self.page.locator('.clio__input').press('Enter')

        expect(self.page.locator('.clio__message--notice')).to_have_text('Too many questions: wait a minute.')
        expect(self.owl()).to_have_attribute('data-animation', 'escribir')
        expect(self.owl()).to_have_attribute('data-animation', 'posada', timeout=2500)
        self.assertEqual(self.shown(), ['pensar', 'escribir', 'posada'])


# A fixed "now" for the memory tests, at noon UTC with the browser in UTC, so "the same day" never straddles midnight
NOW = datetime(2026, 6, 15, 12, tzinfo=UTC)


def iso(moment):
    return moment.strftime('%Y-%m-%dT%H:%M:%S.') + f'{moment.microsecond // 1000:03}Z'


class ClioMemoryTests(ClioBrowserTestCase):
    """FR68-FR73, FR80: with "Remember me in this browser" checked, Clio remembers them between visits (clio.js)."""

    def setUp(self):
        self.clio = FakeClio()
        self.new_page(color_scheme='dark', timezone_id='UTC')

    def new_page(self, **options):
        super().new_page(**options)
        self.context.clock.set_fixed_time(NOW)

    def new_tab(self, path):
        """Another tab of the same browser: the same local storage, a session storage of its own."""
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)
        self.visit(path)
        self.page.evaluate('clio.ready')

    def remember_me(self):
        return self.page.get_by_role('checkbox', name='Remember me in this browser')

    def clio_keys(self):
        return self.page.evaluate('Object.keys(localStorage).filter(key => key.startsWith("clio"))')

    def said(self):
        return self.page.locator('.clio-balloon__text')

    def memory(self):
        return self.page.evaluate('JSON.parse(localStorage.getItem("clio-memory"))')

    def session(self):
        return self.page.evaluate('JSON.parse(sessionStorage.getItem("clio"))')

    def remembered(self, last, visits=2, conversation_id=CONVERSATION, path=None):
        """A browser that said yes on an earlier visit, back on a new one: a new tab with that record."""
        self.visit(reverse_in('en', 'main:index'))
        record = {'conversationId': conversation_id, 'visits': visits, 'last': iso(last)}
        self.page.evaluate('record => localStorage.setItem("clio-memory", JSON.stringify(record))', record)
        self.new_tab(path or reverse_in('en', 'main:cv'))

    def test_the_first_open_shows_only_the_conversation(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()

        # Nothing above or below the conversation: the head, the log and the form
        expect(self.page.locator('[data-clio-consent]')).to_have_count(0)
        expect(self.page.locator('.clio__notice')).to_have_count(0)
        expect(self.menu()).to_be_hidden()
        expect(self.page.locator('.clio__title')).to_have_text('Clio · AI')
        self.open_menu()
        expect(self.remember_me()).not_to_be_checked()
        self.assertEqual(self.clio_keys(), [])

    def test_checking_keeps_only_three_things(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertIsNone(self.memory())

        self.open_menu()
        self.remember_me().check()

        # One click, and the menu stays open
        expect(self.remember_me()).to_be_checked()
        expect(self.menu()).to_be_visible()
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 1, 'last': iso(NOW)})

        # The next answer's id goes in, and nothing else
        self.clio.reply(answer('New.', conversation_id='11111111-2222-3333-4444-555555555555'))
        self.ask('Again')
        self.wait_for_answer(2)
        self.assertEqual(
            self.memory(), {'conversationId': '11111111-2222-3333-4444-555555555555', 'visits': 1, 'last': iso(NOW)}
        )
        # The request is as it always was, and says memory is on
        self.assertEqual(
            set(self.clio.requests[1]),
            {'message', 'page_language', 'conversation_id', 'page_path', 'page_title', 'memory'},
        )
        self.assertEqual(self.clio.requests[1]['memory'], 'on')

        # Still checked on the next page, which is the same visit
        self.visit(reverse_in('en', 'main:cv'))
        self.open_menu()
        expect(self.remember_me()).to_be_checked()
        self.assertEqual(self.memory()['visits'], 1)

    def test_a_check_the_browser_refuses_to_keep_stays_unchecked(self):
        self.page.add_init_script(
            """
            const setItem = Storage.prototype.setItem;
            Storage.prototype.setItem = function (key, value) {
                if (this === window.localStorage) {
                    throw new Error("quota");
                }
                return setItem.call(this, key, value);
            };
            """
        )
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()

        self.remember_me().click()

        expect(self.remember_me()).not_to_be_checked()
        self.assertIsNone(self.memory())
        self.ask('Hi')
        self.wait_for_answer()
        self.assertIsNone(self.memory())

    def test_unchecking_clears_the_record_and_the_chat_goes_on(self):
        # A tab within the visit, so opening the chat sends nothing
        self.remembered(NOW - timedelta(minutes=10))
        self.open_chat()
        self.open_menu()
        expect(self.remember_me()).to_be_checked()

        self.remember_me().uncheck()

        expect(self.remember_me()).not_to_be_checked()
        expect(self.menu()).to_be_visible()
        self.assertEqual(self.clio_keys(), [])
        # The chat carries on in this tab's session storage, and nothing goes back to local storage
        self.page.keyboard.press('Escape')
        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['conversation_id'], CONVERSATION)
        self.assertEqual(self.session()['conversationId'], CONVERSATION)
        self.assertEqual(self.clio_keys(), [])

    def test_a_return_visit_shows_the_box_checked(self):
        self.clio.reply(answer('Welcome back.'))
        self.remembered(NOW - timedelta(days=2))
        expect(self.said()).to_have_text('Visit 3.')

        self.open_chat()
        self.wait_for_answer()
        self.open_menu()

        expect(self.remember_me()).to_be_checked()
        self.assertEqual(self.clio.requests[0]['trigger'], 'returning-visitor')

    def test_another_tabs_check_shows_when_the_menu_opens_again(self):
        self.visit(reverse_in('en', 'main:index'))
        tab_b = self.page
        self.open_chat()
        self.open_menu()
        expect(self.remember_me()).not_to_be_checked()
        self.page.keyboard.press('Escape')

        # Tab A checks "Remember me" after a question of its own
        self.new_tab(reverse_in('en', 'main:cv'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.open_menu()
        self.remember_me().check()

        # Tab B, loaded before, reads it again when its menu opens
        self.page = tab_b
        self.open_menu()
        expect(self.remember_me()).to_be_checked()
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 1, 'last': iso(NOW)})

        # And an uncheck in tab B shows in tab A
        self.remember_me().uncheck()
        self.page = self.context.pages[-1]
        self.page.keyboard.press('Escape')
        self.open_menu()
        expect(self.remember_me()).not_to_be_checked()

    def test_checking_over_another_tabs_record_keeps_it_as_it_is(self):
        self.visit(reverse_in('en', 'main:index'))
        tab_b = self.page
        self.open_chat()
        self.open_menu()
        expect(self.remember_me()).not_to_be_checked()

        # Tab A checks "Remember me" after a question of its own, while tab B's menu stays open
        self.new_tab(reverse_in('en', 'main:cv'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.open_menu()
        self.remember_me().check()

        # Tab B, with no conversation of its own, checks without reopening its menu
        self.page = tab_b
        self.remember_me().check()

        expect(self.remember_me()).to_be_checked()
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 1, 'last': iso(NOW)})

    def test_an_uncheck_in_another_tab_stops_the_returning_visitor_hint(self):
        self.remembered(NOW - timedelta(days=2))
        expect(self.said()).to_have_text('Visit 3.')
        tab_a = self.page

        # Another tab of the same visit unchecks "Remember me"
        self.new_tab(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()
        self.remember_me().uncheck()
        self.assertIsNone(self.memory())

        # The first tab, opened after that, only opens the chat
        self.page = tab_a
        self.open_chat()
        self.page.wait_for_timeout(200)

        self.assertEqual(self.clio.requests, [])
        expect(self.page.locator('.clio__message--stage')).to_have_count(0)

    def test_without_local_storage_the_menu_has_no_box(self):
        self.page.add_init_script(
            'Object.defineProperty(window, "localStorage", {get() { throw new Error("refused"); }})'
        )
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()

        expect(self.page.locator('[data-clio-memory-row]')).to_have_count(0)
        expect(self.menu().get_by_role('button', name='New conversation')).to_be_visible()
        expect(self.menu().get_by_role('link', name='Privacy')).to_be_visible()
        self.page.keyboard.press('Escape')
        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['conversation_id'], None)

    def test_a_whole_visit_without_the_box_keeps_nothing_of_clios(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.new_conversation()
        self.ask('Again')
        self.wait_for_answer(1)
        self.visit(reverse_in('en', 'main:cv'))
        self.page.evaluate('clio.trigger("owl-first-click")')
        self.wait_for_answer(2)

        self.assertEqual(self.clio_keys(), [])
        self.assertEqual(self.page.evaluate('localStorage.length'), 0)

    def test_a_third_visit_is_welcomed_by_the_owl(self):
        self.remembered(NOW - timedelta(days=2))

        expect(self.said()).to_have_text('Visit 3.')
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 3, 'last': iso(NOW), 'spoke': 3})
        # By the owl: above her on the fixed perch, left-aligned with her, while she shows her record
        owl = self.page.locator('[data-clio-owl]')
        expect(owl).to_have_attribute('data-animation', 'tu-ficha')
        box = self.page.locator('.clio-balloon').bounding_box()
        perch = owl.bounding_box()
        self.assertAlmostEqual(box['y'] + box['height'], perch['y'] - 8, delta=1)
        self.assertAlmostEqual(box['x'], perch['x'], delta=1)
        # The visit's one unasked message
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')
        # Closable, and she is back to posada
        self.page.locator('.clio-balloon').get_by_role('button', name='Close').click()
        expect(self.said()).to_have_count(0)
        expect(owl).to_have_attribute('data-animation', 'posada')

        # Once per visit
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.ready')
        expect(self.said()).to_have_count(0)
        self.assertEqual(self.memory()['visits'], 3)

    def test_on_the_rail_the_welcome_sits_in_the_margin_by_her(self):
        self.new_page(color_scheme='dark', timezone_id='UTC', viewport={'width': 1425, 'height': 900})
        self.remembered(NOW - timedelta(days=2))

        expect(self.said()).to_have_text('Visit 3.')
        expect(self.page.locator('[data-clio-owl]')).to_have_attribute('data-mode', 'rail')
        balloon = self.page.locator('.clio-balloon')
        box = balloon.bounding_box()
        owl = self.page.locator('[data-clio-owl]').bounding_box()
        self.assertAlmostEqual(box['x'], owl['x'], delta=1)
        # Over nothing the visitor can click
        for clickable in self.page.locator('a[href]:visible, main button:visible, header button:visible').all():
            self.assertFalse(overlap(box, clickable.bounding_box()))

    def test_a_click_on_the_welcome_opens_the_chat(self):
        self.clio.reply(answer('Welcome back.'))
        self.remembered(NOW - timedelta(days=2))
        expect(self.said()).to_have_text('Visit 3.')

        self.said().click()

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.said()).to_have_count(0)
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['trigger'], 'returning-visitor')

    def test_opened_first_the_conversation_carries_the_welcome(self):
        self.clio.reply(answer('Welcome back.'))
        self.remembered(NOW - timedelta(days=2))

        # Before the owl's 1.5 s
        self.open_chat()

        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['trigger'], 'returning-visitor')
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')
        self.page.locator('[data-clio-close]').click()
        self.page.wait_for_timeout(2000)
        expect(self.said()).to_have_count(0)
        self.assertIsNone(self.page.evaluate('clio.welcome(() => true)'))

    def returning_with_no_room(self, cover='a', width=1425, height=900):
        """A return (1425 px by default) with a link, or text, over the window: no room for the welcome (§6, §9.1)."""
        self.context.close()
        self.context = self.browser.new_context(
            color_scheme='dark', timezone_id='UTC', viewport={'width': width, 'height': height}
        )
        self.context.clock.install(time=NOW)
        self.context.add_init_script(
            f"const tag = '{cover}';"
            + """document.addEventListener('DOMContentLoaded', () => {
                const cover = document.createElement(tag);
                if (tag === 'a') {
                    cover.href = '#';
                } else {
                    cover.textContent = 'Some words being read. '.repeat(2000);
                }
                cover.id = 'cover';
                cover.style.cssText = 'position: fixed; inset: 0; z-index: 1; margin: 0; overflow: hidden;';
                document.body.append(cover);
            });"""
        )
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)
        self.remembered(NOW - timedelta(days=2))
        self.page.clock.run_for(2000)
        expect(self.said()).to_have_count(0)

    def free_the_page_and_stop_scrolling(self):
        self.page.evaluate("document.getElementById('cover').remove(); window.dispatchEvent(new Event('scrollend'))")

    def test_with_no_room_the_welcome_waits_for_a_scroll_stop_with_some(self):
        self.returning_with_no_room()

        self.page.clock.run_for(5000)
        self.free_the_page_and_stop_scrolling()

        expect(self.said()).to_have_text('Visit 3.')
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')

    def test_the_welcome_is_placed_where_she_sits_while_she_still_slides_back_from_a_duck(self):
        self.returning_with_no_room()
        # Fully out of the view, then a slow way back, so the welcome comes while she is still off the left edge
        self.page.add_style_tag(content='[data-clio-owl] { transition: none !important; }')
        self.page.clock.run_for(5000)
        self.assertLess(self.page.evaluate("document.querySelector('[data-clio-owl]').getBoundingClientRect().left"), 0)
        self.page.add_style_tag(content='[data-clio-owl] { transition: transform 60s linear !important; }')
        self.free_the_page_and_stop_scrolling()

        expect(self.said()).to_have_text('Visit 3.')
        balloon = self.page.locator('.clio-balloon').bounding_box()
        self.assertEqual(round(balloon['x']), 16)

    def test_with_no_room_for_twenty_seconds_the_welcome_is_dropped_and_not_counted(self):
        self.returning_with_no_room()

        self.page.clock.run_for(21000)
        self.free_the_page_and_stop_scrolling()
        self.page.clock.run_for(2000)

        expect(self.said()).to_have_count(0)
        self.assertIsNone(self.page.evaluate('sessionStorage.getItem("clio-spoke")'))

    def test_text_being_read_under_her_also_makes_the_welcome_wait(self):
        # Text only counts in the middle of the view (25 % to 75 % of its height): on the fixed perch of a window
        # 500 px high, the welcome's one place, above her, reaches into it
        self.returning_with_no_room(cover='p', width=1265, height=500)

        self.page.clock.run_for(5000)
        expect(self.said()).to_have_count(0)
        # The page's own text under her goes too, so only the cover was in the way
        self.page.evaluate("document.querySelector('main').style.visibility = 'hidden'")
        self.free_the_page_and_stop_scrolling()

        expect(self.said()).to_have_text('Visit 3.')

    def test_a_welcome_never_shown_on_the_first_page_is_not_shown_on_the_next(self):
        self.clio.reply(answer('Welcome back.'))
        self.returning_with_no_room()

        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.ready')
        self.free_the_page_and_stop_scrolling()
        self.page.clock.run_for(3000)

        expect(self.page.locator('.clio-balloon')).to_have_count(0)
        self.assertIsNone(self.page.evaluate('sessionStorage.getItem("clio-spoke")'))
        # The conversation carries it instead
        self.open_chat()
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['trigger'], 'returning-visitor')

    def test_an_owl_click_first_is_the_visits_message(self):
        self.remembered(NOW - timedelta(days=2))

        # Before the owl's 1.5 s
        self.page.locator('[data-clio-owl]').click()

        self.wait_for_answer()
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')
        self.page.locator('[data-clio-close]').click()
        self.page.wait_for_timeout(2000)
        expect(self.said()).to_have_count(0)

    def test_on_a_phone_the_welcome_waits_for_the_chat(self):
        self.new_page(color_scheme='dark', timezone_id='UTC', viewport={'width': 375, 'height': 812})
        self.remembered(NOW - timedelta(days=100), visits=4)

        self.page.wait_for_timeout(2000)
        expect(self.said()).to_have_count(0)

        # Expired: no returning-visitor turn to carry it, so it is a line of Clio's in the log, said once
        self.open_chat()
        expect(self.page.locator('.clio__message--line')).to_have_text(['Your record expired.'])
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')
        self.ask('Hi')
        self.wait_for_answer()
        self.assert_events(self.clio.requests[0]['events'], [('memory-expired', '/en/cv/')])
        self.page.keyboard.press('Escape')
        self.open_chat()
        expect(self.page.locator('.clio__message--line')).to_have_count(1)

    def test_a_visit_without_its_phrase_has_no_balloon(self):
        self.remembered(NOW - timedelta(days=2), visits=3)

        self.assertEqual(self.memory()['visits'], 4)
        self.page.wait_for_timeout(200)
        expect(self.said()).to_have_count(0)

    def test_a_visit_without_the_catalog_has_no_balloon(self):
        self.clio.catalog = (503, '{"detail": "down"}')
        self.remembered(NOW - timedelta(days=2))

        self.assertEqual(self.memory()['visits'], 3)
        self.page.wait_for_timeout(200)
        expect(self.said()).to_have_count(0)

    def test_a_return_on_the_same_day(self):
        self.remembered(NOW - timedelta(hours=2))

        expect(self.said()).to_have_text('Back again today.')
        self.assertEqual(self.memory()['visits'], 3)

    def test_a_return_after_a_long_absence(self):
        self.remembered(NOW - timedelta(days=40), visits=6)

        expect(self.said()).to_have_text('Long time no see.')
        self.assertEqual(self.memory()['visits'], 7)

    def test_an_expired_record(self):
        self.remembered(NOW - timedelta(days=100), visits=4)

        expect(self.said()).to_have_text('Your record expired.')
        self.assertEqual(self.memory(), {'conversationId': None, 'visits': 1, 'last': iso(NOW), 'spoke': 1})

        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual(len(self.clio.requests), 1)
        self.assertNotIn('trigger', self.clio.requests[0])
        self.assertIsNone(self.clio.requests[0]['conversation_id'])
        # What she said by the owl goes with it
        self.assert_events(self.clio.requests[0]['events'], [('memory-expired', '/en/cv/')])
        self.assertEqual(self.memory()['conversationId'], CONVERSATION)

    def test_within_thirty_minutes_or_on_another_page_it_is_the_same_visit(self):
        # A new tab ten minutes after the last page
        self.remembered(NOW - timedelta(minutes=10))
        self.page.wait_for_timeout(200)
        expect(self.said()).to_have_count(0)
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 2, 'last': iso(NOW)})
        # It carries on the remembered conversation
        self.open_chat()
        self.assertEqual(len(self.clio.requests), 0)
        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['conversation_id'], CONVERSATION)

        # Another page of a marked tab, within the 30 minutes
        record = {'conversationId': CONVERSATION, 'visits': 2, 'last': iso(NOW - timedelta(minutes=20))}
        self.page.evaluate('record => localStorage.setItem("clio-memory", JSON.stringify(record))', record)
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.ready')
        expect(self.said()).to_have_count(0)
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 2, 'last': iso(NOW)})

    def test_opening_the_chat_on_a_return_tells_clio_once(self):
        self.clio.reply(answer('Welcome back.'))
        self.remembered(NOW - timedelta(days=2))
        expect(self.said()).to_have_text('Visit 3.')

        self.open_chat()

        expect(self.last_answer()).to_have_text('Welcome back.')
        expect(self.page.locator('.clio__message--stage')).to_have_text('You come back.')
        self.assertEqual(
            self.clio.requests,
            [
                {
                    'trigger': 'returning-visitor',
                    'page_language': 'en',
                    'conversation_id': CONVERSATION,
                    'page_path': '/en/cv/',
                    'page_title': 'Nestor Bracho',
                    'memory': 'on',
                    'events': self.clio.requests[0]['events'],
                }
            ],
        )
        self.assert_events(self.clio.requests[0]['events'], [('welcome-visit-3', '/en/cv/')])

        self.page.locator('[data-clio-close]').click()
        self.open_chat()
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.open()')
        expect(self.page.locator('.clio__panel')).to_be_visible()
        self.assertEqual(len(self.clio.requests), 1)

    def test_clio_open_also_tells_clio(self):
        self.remembered(NOW - timedelta(days=2))

        self.page.evaluate('clio.open()')

        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['trigger'], 'returning-visitor')

    def test_a_turn_sent_first_uses_up_the_hint(self):
        self.remembered(NOW - timedelta(days=2))
        self.page.evaluate('clio.trigger("owl-first-click")')
        self.wait_for_answer()
        self.page.locator('[data-clio-close]').click()

        self.open_chat()

        self.assertEqual([request['trigger'] for request in self.clio.requests], ['owl-first-click'])
        self.assertEqual(self.clio.requests[0]['conversation_id'], CONVERSATION)

    def test_where_the_hint_cannot_be_sent_the_chat_only_opens(self):
        # Capitals break Clio's rule for the path
        self.remembered(NOW - timedelta(days=2), path='/en/No_Such_Page/')

        self.open_chat()

        self.assertEqual(len(self.clio.requests), 0)
        expect(self.page.locator('.clio__message--stage')).to_have_count(0)

    def test_new_chat_drops_the_remembered_id(self):
        self.remembered(NOW - timedelta(days=2))
        self.open_chat()
        self.wait_for_answer()

        self.new_conversation()

        self.assertEqual(self.memory(), {'conversationId': None, 'visits': 3, 'last': iso(NOW), 'spoke': 3})
        self.assertIsNone(self.session()['conversationId'])
        self.ask('Hi')
        self.wait_for_answer()
        self.assertIsNone(self.clio.requests[1]['conversation_id'])

    def test_forgotten_turns_memory_off(self):
        for status, reason in [(200, 'answered'), (429, 'rate_limited')]:
            with self.subTest(status=status):
                # A browser and a stand-in of its own for each case, so no reply is left over from the other
                self.clio = FakeClio()
                self.new_page(color_scheme='dark', timezone_id='UTC')
                self.clio.reply(answer('Welcome back.'))
                self.clio.reply({**answer('Forgotten.', reason=reason), 'forgotten': True}, status=status)
                self.remembered(NOW - timedelta(days=2), visits=4)
                self.open_chat()
                self.wait_for_answer()

                self.ask('Forget me')
                expect(self.last_answer()).to_have_text('Forgotten.')

                # FR83: the record goes, counter and date with it
                self.assertIsNone(self.memory())
                self.assertEqual(self.clio_keys(), [])
                self.assertIsNone(self.session()['conversationId'])

    def test_an_answered_turn_moves_last_and_a_failed_one_does_not(self):
        self.remembered(NOW - timedelta(minutes=10))
        later = NOW + timedelta(minutes=40)
        self.context.clock.set_fixed_time(later)
        self.open_chat()

        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual(self.memory()['last'], iso(later))

        self.clio.reply({'detail': 'Clio is unavailable right now.'}, status=503)
        self.context.clock.set_fixed_time(later + timedelta(minutes=5))
        self.ask('Again')
        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        self.assertEqual(self.memory()['last'], iso(later))

    def restored_open_on_a_new_visit(self, later):
        """The chat left open in the tab, and the tab reloaded on a new visit (§9.1): the panel opens with the page."""
        self.remembered(NOW - timedelta(minutes=10))
        self.open_chat()
        self.page.evaluate('document.activeElement.blur()')
        self.context.clock.set_fixed_time(later)
        self.page.reload()
        expect(self.page.locator('[data-clio]')).to_have_attribute('data-started', '')
        expect(self.page.locator('.clio__panel')).to_be_visible()

    def test_a_panel_restored_open_on_a_new_visit_carries_the_welcome(self):
        self.clio.reply(answer('Welcome back.'))
        later = NOW + timedelta(minutes=31)

        self.restored_open_on_a_new_visit(later)

        # The returning-visitor turn says it, once the catalog is in, and leaves the focus where it was
        expect(self.page.locator('.clio__message--stage')).to_have_text('You come back.')
        expect(self.last_answer()).to_have_text('Welcome back.')
        self.assertEqual([request.get('trigger') for request in self.clio.requests], ['returning-visitor'])
        # Said by the turn, not as a phrase of its own: nothing to report with it
        self.assertEqual(self.clio.requests[0].get('events', []), [])
        expect(self.page.locator('.clio__input')).not_to_be_focused()
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 3, 'last': iso(later), 'spoke': 3})

        # Never twice: no balloon when the visitor closes it, none on reopening, no second turn
        self.page.locator('[data-clio-close]').click()
        self.page.wait_for_timeout(2000)
        expect(self.said()).to_have_count(0)
        self.open_chat()
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.ready')
        self.page.wait_for_timeout(2000)
        expect(self.said()).to_have_count(0)
        self.assertEqual(len(self.clio.requests), 1)

    def test_a_panel_restored_open_on_an_expired_visit_says_it_once_the_catalog_is_in(self):
        later = NOW + timedelta(days=100)
        self.clio.hold_catalog = True

        self.restored_open_on_a_new_visit(later)

        # Waiting for the catalog, nothing yet; then memory-expired as a line of Clio's in the log
        self.page.wait_for_timeout(300)
        expect(self.page.locator('.clio__message--line')).to_have_count(0)
        self.clio.release_catalog()
        expect(self.page.locator('.clio__message--line')).to_have_text(['Your record expired.'])
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')
        self.assertEqual(self.memory(), {'conversationId': None, 'visits': 1, 'last': iso(later), 'spoke': 1})
        self.page.wait_for_timeout(2000)
        expect(self.said()).to_have_count(0)

        # No returning-visitor turn: the next question goes in a new conversation, with what she said
        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual(len(self.clio.requests), 1)
        self.assertNotIn('trigger', self.clio.requests[0])
        self.assert_events(self.clio.requests[0]['events'], [('memory-expired', '/en/cv/')])
        self.page.keyboard.press('Escape')
        self.open_chat()
        expect(self.page.locator('.clio__message--line')).to_have_count(1)

    def test_a_panel_closed_before_the_catalog_keeps_the_expired_notice_for_the_next_opening(self):
        self.clio.hold_catalog = True
        self.restored_open_on_a_new_visit(NOW + timedelta(days=100))

        self.page.locator('[data-clio-close]').click()
        self.clio.release_catalog()
        self.page.evaluate('clio.ready')
        expect(self.page.locator('.clio__message--line')).to_have_count(0)

        self.open_chat()
        expect(self.page.locator('.clio__message--line')).to_have_text(['Your record expired.'])
        self.assertEqual(self.page.evaluate('sessionStorage.getItem("clio-spoke")'), '1')

    def test_a_panel_restored_open_in_the_same_visit_sends_nothing(self):
        self.restored_open_on_a_new_visit(NOW + timedelta(minutes=5))
        self.page.evaluate('clio.ready')
        self.page.wait_for_timeout(500)

        self.assertEqual(self.clio.requests, [])
        expect(self.page.locator('.clio__message--stage')).to_have_count(0)

    def test_a_return_without_a_remembered_conversation(self):
        self.remembered(NOW - timedelta(days=2), conversation_id=None)

        self.assertEqual(self.memory(), {'conversationId': None, 'visits': 3, 'last': iso(NOW)})
        self.page.wait_for_timeout(200)
        expect(self.said()).to_have_count(0)
        self.open_chat()
        self.assertEqual(len(self.clio.requests), 0)

    def test_a_marked_tab_past_thirty_minutes_counts_a_new_visit(self):
        self.remembered(NOW - timedelta(minutes=10))
        self.assertEqual(self.memory()['visits'], 2)

        later = NOW + timedelta(minutes=31)
        self.context.clock.set_fixed_time(later)
        self.page.reload()
        self.page.evaluate('clio.ready')

        expect(self.said()).to_have_text('Back again today.')
        self.assertEqual(self.memory(), {'conversationId': CONVERSATION, 'visits': 3, 'last': iso(later), 'spoke': 3})

    def test_a_last_in_the_future_counts_a_new_visit(self):
        self.remembered(NOW + timedelta(minutes=5))

        expect(self.said()).to_have_text('Back again today.')
        self.assertEqual(self.memory()['visits'], 3)

    def test_an_id_another_tab_dropped_stays_dropped(self):
        self.remembered(NOW - timedelta(minutes=10))
        tab_b = self.page
        # Tab A starts a new chat
        self.new_tab(reverse_in('en', 'main:index'))
        self.open_chat()
        self.new_conversation()
        self.assertIsNone(self.memory()['conversationId'])

        # Tab B, loaded before, gets an answer in the old conversation
        self.page = tab_b
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()

        self.assertEqual(self.clio.requests[0]['conversation_id'], CONVERSATION)
        self.assertEqual(self.memory(), {'conversationId': None, 'visits': 2, 'last': iso(NOW)})


class ClioMemoryOfferTests(ClioBrowserTestCase):
    """Story 16.3: each request says where memory stands, and Clio's offer to remember carries a button (clio.js)."""

    LINE = 'Shall I open a file on you in the archive?'

    def offer_answer(self, text='Here is your answer.', offer=True, line=LINE):
        """An answer as Clio sends it: the line comes with an offer, and is null without one."""
        return {**answer(text), 'memory_offer': offer, 'memory_offer_line': line if offer is True else None}

    def offer(self):
        return self.page.locator('.clio__offer')

    def accept(self):
        return self.offer().get_by_role('button', name='Remember me in this browser')

    def decline(self):
        return self.offer().get_by_role('button', name='No, thanks')

    def remember_me(self):
        return self.page.get_by_role('checkbox', name='Remember me in this browser')

    def clio_keys(self):
        return self.page.evaluate('Object.keys(localStorage).filter(key => key.startsWith("clio"))')

    def declined(self):
        return self.page.evaluate('sessionStorage.getItem("clio-memory-declined")')

    def input(self):
        return self.page.locator('.clio__input')

    def asked(self, question, count):
        """Asks, waits for the count-th answer and returns what the request said about memory."""
        self.ask(question)
        self.wait_for_answer(count)
        return self.clio.requests[-1].get('memory', 'absent')

    def offered(self):
        """On the home page with the chat open, Clio's first answer carries the offer."""
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.clio.reply(self.offer_answer())
        self.ask('Hi')
        self.wait_for_answer()
        expect(self.offer()).to_have_count(1)

    def test_each_request_says_where_memory_stands(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.assertEqual(self.asked('Hi', 1), 'off')

        self.open_menu()
        self.remember_me().check()
        self.assertEqual(self.asked('Again', 2), 'on')

        self.open_menu()
        self.remember_me().uncheck()
        self.assertEqual(self.asked('Once more', 3), 'off')

    def test_the_button_only_comes_with_memory_offer(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.ask('Hi')
        self.wait_for_answer()
        self.clio.reply(self.offer_answer(offer=False))
        self.ask('Again')
        self.wait_for_answer(2)
        self.clio.reply(self.offer_answer(offer='yes'))
        self.ask('And again')
        self.wait_for_answer(3)
        expect(self.offer()).to_have_count(0)

        self.clio.reply(self.offer_answer())
        self.ask('One more')
        self.wait_for_answer(4)
        # Under that answer, and only there
        expect(self.last_answer().locator('.clio__offer')).to_have_count(1)
        expect(self.offer()).to_have_count(1)
        expect(self.accept()).to_be_visible()
        expect(self.decline()).to_have_text('×')

        # A refusal or an error never offers
        self.clio.reply({**self.offer_answer('Slow down.', offer=True), 'reason': 'rate_limited'}, status=429)
        self.ask('Fast')
        expect(self.last_answer()).to_have_text('Slow down.')
        expect(self.last_answer().locator('.clio__offer')).to_have_count(0)
        expect(self.offer()).to_have_count(1)

    def test_accepting_turns_memory_on_and_checks_the_box(self):
        self.offered()
        self.assertEqual(self.clio_keys(), [])

        self.accept().click()

        expect(self.offer()).to_have_count(0)
        expect(self.input()).to_be_focused()
        self.assertEqual(self.clio_keys(), ['clio-memory'])
        self.assertEqual(self.page.evaluate('JSON.parse(localStorage.getItem("clio-memory"))')['visits'], 1)
        self.open_menu()
        expect(self.remember_me()).to_be_checked()
        self.assertEqual(self.asked('Again', 2), 'on')
        # Gone for good: not back on the next page
        self.visit(reverse_in('en', 'main:cv'))
        expect(self.page.locator('.clio__message--clio:not(.clio__message--welcome)')).to_have_count(2)
        expect(self.offer()).to_have_count(0)

    def test_declining_lasts_for_the_tab_and_keeps_nothing_local(self):
        self.offered()

        self.decline().click()

        expect(self.offer()).to_have_count(0)
        expect(self.input()).to_be_focused()
        self.assertEqual(self.clio_keys(), [])
        self.assertIsNotNone(self.declined())
        self.assertEqual(self.asked('Again', 2), 'declined')
        # An offer while declined has no button
        self.clio.reply(self.offer_answer())
        self.assertEqual(self.asked('And again', 3), 'declined')
        expect(self.offer()).to_have_count(0)

        self.visit(reverse_in('en', 'main:cv'))
        self.open_chat()
        self.assertEqual(self.asked('On another page', 4), 'declined')
        self.assertEqual(self.clio_keys(), [])

    def test_the_offer_works_from_the_keyboard(self):
        for key, control, expected in [('Enter', 'decline', 'declined'), (' ', 'accept', 'on')]:
            with self.subTest(key=key, control=control):
                self.clio = FakeClio()
                self.new_page(color_scheme='dark')
                self.offered()
                self.input().focus()

                # The × is the log's last control, right before the field; the button just before it
                self.page.keyboard.press('Shift+Tab')
                if control == 'accept':
                    self.page.keyboard.press('Shift+Tab')
                focused = self.accept() if control == 'accept' else self.decline()
                expect(focused).to_be_focused()
                self.assertTrue(focused.evaluate('element => element.matches(":focus-visible")'))
                self.assertEqual(focused.evaluate('element => getComputedStyle(element).outlineStyle'), 'solid')

                self.page.keyboard.press(key)

                expect(self.offer()).to_have_count(0)
                expect(self.input()).to_be_focused()
                self.assertEqual(self.asked('Again', 2), expected)

    def test_without_a_click_nothing_is_kept_and_the_offer_waits(self):
        self.offered()

        # On another page of the tab, still under that answer
        self.visit(reverse_in('en', 'main:cv'))
        self.open_chat()
        expect(self.last_answer().locator('.clio__offer')).to_have_count(1)
        self.assertEqual(self.clio_keys(), [])
        self.assertIsNone(self.declined())
        self.assertEqual(self.asked('Again', 2), 'off')
        expect(self.offer()).to_have_count(1)

    def test_the_box_overrides_a_no_and_removes_the_offer(self):
        self.offered()
        # Checking the box instead: the offer goes
        self.open_menu()
        self.remember_me().check()
        expect(self.offer()).to_have_count(0)
        # The menu stays open
        self.remember_me().uncheck()

        self.clio.reply(self.offer_answer())
        self.ask('Again')
        self.wait_for_answer(2)
        self.decline().click()
        self.assertEqual(self.asked('Declined', 3), 'declined')

        self.open_menu()
        self.remember_me().check()
        self.assertEqual(self.asked('Checked', 4), 'on')
        self.open_menu()
        self.remember_me().uncheck()
        self.assertIsNone(self.declined())
        self.assertEqual(self.asked('Unchecked', 5), 'off')

    def test_forgotten_turns_memory_off(self):
        for start in ['on', 'declined']:
            with self.subTest(start=start):
                self.clio = FakeClio()
                self.new_page(color_scheme='dark')
                self.offered()
                if start == 'on':
                    self.accept().click()
                else:
                    self.decline().click()
                self.assertEqual(self.asked('Before', 2), start)

                self.clio.reply({**answer('Forgotten.'), 'forgotten': True})
                self.ask('Forget me')
                self.wait_for_answer(3)

                self.assertEqual(self.clio_keys(), [])
                self.assertIsNone(self.declined())
                self.assertEqual(self.asked('After', 4), 'off')

    def test_no_offer_while_memory_is_on(self):
        self.offered()
        self.accept().click()

        self.clio.reply(self.offer_answer())
        self.assertEqual(self.asked('Again', 2), 'on')
        expect(self.offer()).to_have_count(0)

    def test_no_offer_with_forgotten(self):
        self.offered()
        self.accept().click()

        self.clio.reply({**self.offer_answer('Forgotten.'), 'forgotten': True})
        self.ask('Forget me')
        self.wait_for_answer(2)

        expect(self.offer()).to_have_count(0)
        self.assertEqual(self.clio_keys(), [])

    def test_a_new_offer_replaces_the_one_pending(self):
        self.offered()

        self.clio.reply(self.offer_answer('Still happy to remember you.'))
        self.ask('Again')
        self.wait_for_answer(2)

        expect(self.offer()).to_have_count(1)
        expect(self.last_answer().locator('.clio__offer')).to_have_count(1)
        # Not back on the next page either
        self.visit(reverse_in('en', 'main:cv'))
        expect(self.offer()).to_have_count(1)
        expect(self.last_answer().locator('.clio__offer')).to_have_count(1)

    def write_record_behind_the_page(self):
        """Another tab checks "Remember me": a valid record appears without this page knowing."""
        self.page.evaluate(
            """localStorage.setItem("clio-memory", JSON.stringify(
                {conversationId: null, visits: 1, last: new Date().toISOString()}
            ))"""
        )

    def test_a_record_from_elsewhere_removes_the_offer(self):
        for where in ['menu', 'next page']:
            with self.subTest(where=where):
                self.clio = FakeClio()
                self.new_page(color_scheme='dark')
                self.offered()
                self.write_record_behind_the_page()

                if where == 'menu':
                    # Opening the menu, without touching the box
                    self.open_menu()
                    expect(self.remember_me()).to_be_checked()
                else:
                    self.visit(reverse_in('en', 'main:cv'))
                    expect(self.page.locator('[data-clio]')).to_have_attribute('data-started', '')
                    expect(self.last_answer()).to_have_text('Here is your answer.')

                expect(self.offer()).to_have_count(0)

    def test_an_accept_the_browser_refuses_to_keep_leaves_the_box_unchecked(self):
        self.page.add_init_script(
            """
            const setItem = Storage.prototype.setItem;
            Storage.prototype.setItem = function (key, value) {
                if (this === window.localStorage) {
                    throw new Error("quota");
                }
                return setItem.call(this, key, value);
            };
            """
        )
        self.offered()

        self.accept().click()

        expect(self.offer()).to_have_count(0)
        # Nothing was kept, so nothing is confirmed
        expect(self.page.locator('.clio__message--memory')).to_have_count(0)
        self.assertEqual(self.clio_keys(), [])
        self.open_menu()
        expect(self.remember_me()).not_to_be_checked()
        self.assertEqual(self.asked('Again', 2), 'off')

    def test_the_offer_speaks_the_language_of_the_page(self):
        self.visit(reverse_in('es', 'main:index'))
        self.open_chat()
        self.clio.reply(self.offer_answer('Puedo recordarte.'))
        self.ask('Hola')
        self.wait_for_answer()

        expect(self.offer().get_by_role('button', name='Recuérdame en este navegador')).to_be_visible()
        expect(self.offer().get_by_role('button', name='No, gracias')).to_have_text('×')

    def test_the_line_comes_from_the_response_under_the_answer(self):
        self.offered()

        # Under the answer's own words, which stay as Clio wrote them; then the button and the ×
        line = self.offer().locator('.clio__offer-line')
        expect(line).to_have_text(self.LINE)
        self.assertTrue(self.last_answer().inner_text().startswith('Here is your answer.'))
        order = self.offer().evaluate(
            'offer => Array.from(offer.querySelectorAll(".clio__offer-line, button")).map(node => node.textContent)'
        )
        self.assertEqual(order, [self.LINE, 'Remember me in this browser', '×'])
        # Inside the log, not over the page
        self.assertTrue(self.offer().evaluate('offer => offer.closest(".clio__log") !== null'))

        # And on the next page of the tab
        self.visit(reverse_in('en', 'main:cv'))
        self.open_chat()
        expect(self.offer().locator('.clio__offer-line')).to_have_text(self.LINE)

    def test_an_older_clio_without_the_line_gets_the_buttons_alone(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        reply = self.offer_answer()
        del reply['memory_offer_line']
        self.clio.reply(reply)
        self.ask('Hi')
        self.wait_for_answer()

        expect(self.accept()).to_be_visible()
        expect(self.offer().locator('.clio__offer-line')).to_have_count(0)

        # A line that is not a string is no line either
        self.clio.reply(self.offer_answer(line=['not', 'a', 'line']))
        self.ask('Again')
        self.wait_for_answer(2)
        expect(self.offer()).to_have_count(1)
        expect(self.offer().locator('.clio__offer-line')).to_have_count(0)

    def test_accepting_confirms_in_the_log_without_a_request(self):
        self.offered()
        sent = len(self.clio.requests)

        self.accept().click()

        confirmation = self.page.locator('.clio__message--memory')
        expect(confirmation).to_have_text('Done: this browser will remember you. The ⋯ menu undoes it.')
        # Last in the log, where the live region reads it
        self.assertTrue(confirmation.evaluate('node => node === node.parentElement.lastElementChild'))
        self.page.wait_for_timeout(300)
        self.assertEqual(len(self.clio.requests), sent)
        # Still there on the next page
        self.visit(reverse_in('en', 'main:cv'))
        self.open_chat()
        expect(self.page.locator('.clio__message--memory')).to_have_count(1)

    def test_the_confirmation_speaks_the_language_of_the_page(self):
        self.visit(reverse_in('es', 'main:index'))
        self.open_chat()
        self.clio.reply(self.offer_answer('Aquí tienes.', line='¿Te abro ficha en el archivo?'))
        self.ask('Hola')
        self.wait_for_answer()
        expect(self.offer().locator('.clio__offer-line')).to_have_text('¿Te abro ficha en el archivo?')

        self.offer().get_by_role('button', name='Recuérdame en este navegador').click()

        expect(self.page.locator('.clio__message--memory')).to_have_text(
            'Hecho: este navegador te recordará. El menú ⋯ lo deshace.'
        )

    def test_static_replies_never_offer(self):
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        for count, reason in enumerate(['budget_reached', 'disabled'], start=1):
            with self.subTest(reason=reason):
                # Even if one said so: only an answered turn carries the offer
                self.clio.reply({**self.offer_answer('A fixed text.'), 'reason': reason})
                self.ask('Hi ' + reason)
                self.wait_for_answer(count)
                expect(self.offer()).to_have_count(0)

    def test_without_storage_the_field_is_left_out_and_nothing_is_offered(self):
        self.page.add_init_script(
            """
            const getItem = Storage.prototype.getItem;
            Storage.prototype.getItem = function (key) {
                if (this === window.localStorage) {
                    throw new Error("denied");
                }
                return getItem.call(this, key);
            };
            """
        )
        self.visit(reverse_in('en', 'main:index'))
        self.open_chat()
        self.open_menu()
        expect(self.remember_me()).to_have_count(0)
        self.page.keyboard.press('Escape')

        self.clio.reply(self.offer_answer())
        self.assertEqual(self.asked('Hi', 1), 'absent')
        expect(self.offer()).to_have_count(0)


class ClioNavigationTests(ClioBrowserTestCase):
    """FR74/NFR24/NFR25: Clio takes the visitor to another page of the site (static/js/clio.js, clio-owl.js)."""

    # Every value the owl's perch and animation leave, on every page of the test, in order: each change's old value,
    # since two changes in one task are only seen together, after both
    WATCH_OWL = """
        sessionStorage.setItem('owl-changes', sessionStorage.getItem('owl-changes') || '[]');
        new MutationObserver(records => {
            const changes = JSON.parse(sessionStorage.getItem('owl-changes'));
            records.forEach(record => {
                const owl = record.target;
                if (owl.matches('[data-clio-owl]')) {
                    changes.push([location.pathname, record.attributeName, record.oldValue]);
                }
            });
            sessionStorage.setItem('owl-changes', JSON.stringify(changes));
        }).observe(document, {
            subtree: true, attributes: true, attributeOldValue: true, attributeFilter: ['data-perch', 'data-animation'],
        });
    """

    def owl(self):
        return self.page.locator('[data-clio-owl]')

    def start_on_home(self):
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.ready')
        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        self.open_chat()

    def ask_to_go(self, navigation, text='Off we go.'):
        body = answer(text)
        if navigation is not None:
            body['navigation'] = navigation
        self.clio.reply(body)
        self.ask('Take me there')

    def assert_stays(self, path, answers=1):
        """Clio's answer arrives and, well past the pause, the page is the same and the field works."""
        self.wait_for_answer(answers)
        self.page.wait_for_timeout(1300)
        self.assertEqual(self.page.evaluate('location.pathname'), path)
        expect(self.page.locator('.clio__input')).to_be_enabled()
        self.assertIsNone(self.stored_arriving())

    def stored_arriving(self):
        """The page Clio was taking the visitor to, as kept with the chat; None once read."""
        return self.page.evaluate("(JSON.parse(sessionStorage.getItem('clio')) || {}).arriving ?? null")

    def owl_changes(self, path):
        return [
            change[1:]
            for change in self.page.evaluate("JSON.parse(sessionStorage.getItem('owl-changes'))")
            if change[0] == path
        ]

    def test_takes_the_visitor_to_the_page_asked(self):
        cases = reverse_in('en', 'main:cases')
        self.start_on_home()

        self.ask_to_go({'path': cases}, 'To the cases.')

        expect(self.page.locator('.clio__input')).to_be_disabled()
        self.page.wait_for_url(self.live_server_url + cases)
        # Still open, with what was said, and the focus left to the page
        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.page.locator('.clio__log')).to_contain_text('Take me there')
        expect(self.page.locator('.clio__log')).to_contain_text('To the cases.')
        expect(self.page.locator('.clio__input')).to_be_enabled()
        expect(self.page.locator('.clio__input')).not_to_be_focused()
        # The owl lands on the open panel
        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_have_attribute('data-perch', 'panel')
        expect(self.owl()).to_have_attribute('data-animation', 'posada')

        self.ask('And now?')
        self.wait_for_answer(2)
        self.assertEqual(self.clio.requests[1]['conversation_id'], CONVERSATION)
        self.assertEqual(self.clio.requests[1]['page_path'], cases)

    def test_a_null_navigation_moves_nothing(self):
        self.start_on_home()
        self.ask_to_go(None)

        self.assert_stays(reverse_in('en', 'main:index'))

    def test_an_answer_without_navigation_moves_nothing(self):
        self.start_on_home()
        body = answer('Old API.')
        del body['navigation']
        self.clio.reply(body)
        self.ask('Take me there')

        self.assert_stays(reverse_in('en', 'main:index'))

    def test_an_address_of_this_site_goes_to_the_same_page_here(self):
        self.start_on_home()

        self.ask_to_go({'path': 'https://nestorbracho.com/en/blog/x/'})

        self.page.wait_for_url(self.live_server_url + '/en/blog/x/')

    def test_never_leaves_for_another_site_or_a_bad_path(self):
        self.start_on_home()
        bad = [
            'https://evil.example/',
            'javascript:alert(1)',
            '//evil.example/en/',
            'https://nestorbracho.com/admin/',
            7,
        ]
        for count, path in enumerate(bad, 1):
            with self.subTest(path=path):
                self.clio.reply(answer(f'Answer {count}.', navigation={'path': path}))
                self.ask('Take me there')
                self.wait_for_answer(count)
        self.clio.reply(answer('Answer 6.', navigation=reverse_in('en', 'main:cases')))
        self.ask('Take me there')

        self.assert_stays(reverse_in('en', 'main:index'), answers=6)

    def test_only_an_answered_question_leaves(self):
        self.start_on_home()

        self.clio.reply(answer('Clio is off.', reason='disabled', navigation={'path': reverse_in('en', 'main:cases')}))
        self.ask('Take me there')

        self.wait_for_answer()
        self.page.wait_for_timeout(1300)
        self.assertEqual(self.page.evaluate('location.pathname'), reverse_in('en', 'main:index'))
        self.assertIsNone(self.stored_arriving())

    def test_the_page_already_open_moves_nothing(self):
        self.start_on_home()

        self.ask_to_go({'path': reverse_in('en', 'main:index')})

        self.assert_stays(reverse_in('en', 'main:index'))

    def test_never_leaves_on_a_refusal_or_an_error(self):
        self.start_on_home()
        refusal = answer('Too many.', navigation={'path': reverse_in('en', 'main:cases')})
        self.clio.reply(refusal, status=429, headers={'Retry-After': '1'})
        self.ask('Take me there')
        expect(self.page.locator('.clio__message--notice')).to_have_count(1)
        self.page.wait_for_timeout(1300)
        self.clio.reply(refusal, status=502)
        self.ask('Take me there')
        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        self.page.wait_for_timeout(1300)

        self.assertEqual(self.page.evaluate('location.pathname'), reverse_in('en', 'main:index'))

    def test_with_reduced_motion_she_disappears_and_appears_at_the_next_perch(self):
        self.new_page(color_scheme='dark', reduced_motion='reduce')
        self.context.add_init_script(self.WATCH_OWL)
        home = reverse_in('en', 'main:index')
        cases = reverse_in('en', 'main:cases')
        self.start_on_home()

        self.ask_to_go({'path': cases})

        expect(self.owl()).to_be_hidden()
        self.page.wait_for_url(self.live_server_url + cases)
        expect(self.owl()).to_be_visible()
        expect(self.owl()).to_have_attribute('data-perch', 'panel')
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        expect(self.page.locator('.clio__panel')).to_be_visible()
        changes = self.owl_changes(home) + self.owl_changes(cases)
        self.assertNotIn(['data-animation', 'vuelo-farol'], changes)
        self.assertNotIn(['data-perch', 'away'], changes)
        self.assertIsNone(self.stored_arriving())

    def test_she_flies_off_with_her_lantern_and_arrives_with_it(self):
        self.context.add_init_script(self.WATCH_OWL)
        self.context.add_init_script(
            "document.addEventListener('clio:leaving', event => sessionStorage.setItem('left-for', event.detail.path))"
        )
        home = reverse_in('en', 'main:index')
        cases = reverse_in('en', 'main:cases')
        self.start_on_home()

        self.ask_to_go({'path': cases})

        expect(self.owl()).to_have_attribute('data-animation', 'vuelo-farol')
        expect(self.owl()).to_have_attribute('data-perch', 'away')
        self.assertEqual(self.page.evaluate('location.pathname'), home)
        self.assertEqual(self.page.evaluate("sessionStorage.getItem('left-for')"), cases)
        self.page.wait_for_url(self.live_server_url + cases)
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        expect(self.owl()).to_have_attribute('data-perch', 'panel')
        # She came in from away with her lantern, and the page she was going to is no longer kept
        changes = self.owl_changes(cases)
        self.assertIn(['data-perch', 'away'], changes)
        self.assertIn(['data-animation', 'vuelo-farol'], changes)
        self.assertIsNone(self.stored_arriving())
        # Her click cycle starts over: the first click asks Clio
        self.page.locator('[data-clio-close]').click()
        self.owl().click()
        self.wait_for_answer(2)
        self.assertEqual(self.clio.requests[1]['trigger'], 'owl-first-click')

    def test_without_an_owl_the_page_still_changes(self):
        self.visit('/en/no-such-page/')
        self.page.evaluate('clio.ready')
        self.open_chat()

        self.ask_to_go({'path': reverse_in('en', 'main:cases')})

        self.page.wait_for_url(self.live_server_url + reverse_in('en', 'main:cases'))
        expect(self.page.locator('.clio__panel')).to_be_visible()

    def test_back_from_the_history_cache_the_page_works_again(self):
        cases = reverse_in('en', 'main:cases')
        asked = []

        # A 204 answers the navigation without a new page, so this one stays, as one restored from the history's
        # cache would
        def no_content(route):
            asked.append(route.request.url)
            route.fulfill(status=204)

        self.page.route(self.live_server_url + cases, no_content)
        self.start_on_home()

        self.ask_to_go({'path': cases})
        expect(self.owl()).to_have_attribute('data-perch', 'away')
        expect(self.page.locator('.clio__input')).to_be_disabled()
        self.page.wait_for_timeout(1300)
        self.assertEqual(asked, [self.live_server_url + cases])
        self.page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")

        self.assertEqual(self.page.evaluate('location.pathname'), reverse_in('en', 'main:index'))
        expect(self.page.locator('.clio__input')).to_be_enabled()
        expect(self.owl()).to_be_visible()
        # The chat stayed open: she is back on it
        expect(self.owl()).to_have_attribute('data-perch', 'panel')
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        self.assertIsNone(self.stored_arriving())


# Catalog v8's whisper (FR91): three lines and the trigger a click on one sends
WHISPERS = {
    'case-read-whisper-1': ('Lo leíste entero.', 'You read it to the end.'),
    'case-read-whisper-2': ('Ese caso tiene más detrás.', 'There is more behind that case.'),
    'case-read-whisper-3': ('Si te sirve, te cuento más.', 'If it helps, I can tell you more.'),
}
WHISPER_CATALOG = {
    **CATALOG,
    'version': 8,
    'entries': CATALOG['entries']
    + [
        {'id': entry_id, 'kind': 'event', 'significant': True, 'label': entry_id, 'phrases': {'es': es, 'en': en}}
        for entry_id, (es, en) in WHISPERS.items()
    ]
    + [
        {
            'id': 'case-read-whisper',
            'kind': 'trigger',
            'significant': False,
            'label': 'The visitor clicked the line you whispered after they read a case to the end',
            'phrases': {'es': 'Sigues el hilo.', 'en': 'You follow the thread.'},
        }
    ],
}

# When the whisper first showed and when each scroll stopped, in the page's ms
RECORD_WHISPER = """() => {
    window.whisperAt = null;
    window.stoppedAt = [];
    new MutationObserver(() => {
        if (window.whisperAt === null && document.querySelector('.clio-balloon--line')) {
            window.whisperAt = performance.now();
        }
    }).observe(document.body, {childList: true, subtree: true});
    window.addEventListener('scrollend', () => window.stoppedAt.push(performance.now()));
}"""


class ClioWhisperTests(ClioBrowserTestCase):
    """Story 16.8 (FR90, FR91): one earned intervention per visit, the whisper after a case read to the end.

    docs/design/clio-owl-experience.md §9.2, with §10.1 to §10.3. The catalog is v8's unless a test says otherwise.
    """

    HEIGHT = 900

    def setUp(self):
        self.clio = FakeClio()
        self.clio.catalog = (200, json.dumps(WHISPER_CATALOG))
        self.new_page(color_scheme='dark', viewport={'width': 1425, 'height': self.HEIGHT})

    def case(self, slug='this-site'):
        return reverse_in('en', 'main:case-detail', slug=slug)

    def owl(self):
        return self.page.locator('[data-clio-owl]')

    def whisper(self):
        return self.page.locator('.clio-balloon--line')

    def line(self):
        return self.whisper().locator('.clio-balloon__text')

    def spoke(self):
        return self.page.evaluate('sessionStorage.getItem("clio-spoke")')

    def visit_and_wait(self, path):
        self.visit(path)
        self.page.evaluate('clio.ready')
        expect(self.owl()).to_be_visible()
        self.page.evaluate(RECORD_WHISPER)

    def scroll_to(self, locator, by_visitor=True):
        """Brings the element's bottom to 30 % down the view, above the reading line (35 %): first with a turn of the
        visitor's wheel, from the right margin where nothing is pointed at, unless by_visitor is false (the browser
        restoring the page, a link to a fragment)."""
        if by_visitor:
            self.page.mouse.move(self.page.viewport_size['width'] - 15, self.HEIGHT / 2)
            self.page.mouse.wheel(0, 120)
            self.page.wait_for_timeout(300)
        locator.evaluate(
            '(element, height) => window.scrollTo('
            '{top: scrollY + element.getBoundingClientRect().bottom - height * 0.3, behavior: "instant"})',
            self.HEIGHT,
        )

    def read_to_the_end(self, by_visitor=True):
        self.scroll_to(self.page.locator('.case-block').last, by_visitor)

    def assert_no_whisper(self, wait=2500):
        self.page.wait_for_timeout(wait)
        expect(self.whisper()).to_have_count(0)

    def whispered(self):
        """Reads the case on this page to the end and waits for the whisper; returns its catalog id."""
        self.read_to_the_end()
        expect(self.whisper()).to_be_visible()
        text = self.line().text_content()
        return next(entry_id for entry_id, (_, en) in WHISPERS.items() if en == text)

    def returning(self, visits, path):
        """A new visit of a browser "Remember me" counted visits times: a new tab, the record already there."""
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate(
            '([id, visits]) => localStorage.setItem("clio-memory", JSON.stringify('
            '{conversationId: id, visits: visits, last: new Date(Date.now() - 2 * 864e5).toISOString()}))',
            [CONVERSATION, visits],
        )
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)
        self.visit_and_wait(path)

    def test_a_case_read_to_the_end_gets_one_line_by_the_owl(self):
        self.visit_and_wait(self.case())

        entry_id = self.whispered()

        # One of the catalog's lines, as a button after the prompt, in terminal style
        self.assertIn(entry_id, WHISPERS)
        whisper = self.whisper()
        self.assertIn('Roboto Mono', whisper.evaluate('e => getComputedStyle(e).fontFamily'))
        self.assertIn('>', self.line().evaluate('e => getComputedStyle(e, "::before").content'))
        self.assertEqual(self.line().evaluate('e => e.tagName'), 'BUTTON')
        expect(self.line()).to_have_accessible_description('Opens the chat with Clio')
        expect(whisper.get_by_role('button', name='Close')).to_be_visible()
        self.assertEqual(whisper.evaluate('e => getComputedStyle(e).animationName'), 'clio-whisper-in')
        # 1.2 s after the scroll stopped
        delay = self.page.evaluate('whisperAt - stoppedAt.filter(at => at <= whisperAt).pop()')
        self.assertGreaterEqual(delay, 1200)
        self.assertLess(delay, 1600)
        # In the margin by her, over nothing the visitor can click, while she looks toward the case
        box = whisper.bounding_box()
        self.assertAlmostEqual(box['x'], self.owl().bounding_box()['x'], delta=1)
        for clickable in self.page.locator('a[href]:visible, main button:visible, header button:visible').all():
            self.assertFalse(overlap(box, clickable.bounding_box()))
        expect(self.owl()).to_have_attribute('data-animation', 'mira-derecha')
        # The visit's one unasked message, from the moment it shows
        self.assertEqual(self.spoke(), '1')

    def test_on_the_home_a_case_cards_bottom_is_the_end_of_a_case(self):
        self.visit_and_wait(reverse_in('en', 'main:index'))

        self.scroll_to(self.page.locator('.case-card').first)

        expect(self.whisper()).to_be_visible()
        self.assertIn(self.line().text_content(), [en for _, en in WHISPERS.values()])

    def test_before_the_end_of_the_case_nothing_shows(self):
        self.visit_and_wait(self.case())

        self.scroll_to(self.page.locator('.case-block').first)

        self.assert_no_whisper()

    def test_it_goes_after_six_seconds_and_she_rests(self):
        self.page.clock.install()
        self.visit_and_wait(self.case())
        self.whispered()

        self.page.clock.run_for(5000)
        expect(self.whisper()).to_be_visible()
        self.page.clock.run_for(1500)

        expect(self.whisper()).to_have_count(0)
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        self.assertEqual(self.spoke(), '1')

    def test_it_stays_while_hovered(self):
        self.page.clock.install()
        self.visit_and_wait(self.case())
        self.whispered()

        self.whisper().hover()
        self.page.clock.run_for(10000)
        expect(self.whisper()).to_be_visible()
        self.page.mouse.move(1410, 450)
        self.page.clock.run_for(6500)

        expect(self.whisper()).to_have_count(0)

    def test_it_goes_on_its_close_button(self):
        self.visit_and_wait(self.case())
        self.whispered()

        self.whisper().get_by_role('button', name='Close').click()

        expect(self.whisper()).to_have_count(0)
        expect(self.owl()).to_have_attribute('data-animation', 'posada')
        expect(self.page.locator('.clio__panel')).to_be_hidden()

    def test_it_goes_on_escape_and_never_opens_the_chat(self):
        self.visit_and_wait(self.case())
        self.whispered()

        self.page.keyboard.press('Escape')

        expect(self.whisper()).to_have_count(0)
        expect(self.page.locator('.clio__panel')).to_be_hidden()
        self.assertEqual(self.clio.requests, [])

    def test_from_the_keyboard_its_words_open_the_chat_and_escape_gives_the_focus_to_her(self):
        self.clio.reply(answer('Glad you read it.'))
        self.visit_and_wait(self.case())
        self.whispered()

        self.line().focus()
        self.page.keyboard.press('Escape')
        expect(self.whisper()).to_have_count(0)
        expect(self.owl()).to_be_focused()

        # The next visit's whisper (a new tab), opened with Enter
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)
        self.visit_and_wait(self.case())
        self.whispered()
        self.line().focus()
        self.page.keyboard.press('Enter')

        expect(self.page.locator('.clio__panel')).to_be_visible()
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['trigger'], 'case-read-whisper')

    def test_a_click_on_its_words_opens_the_chat_with_the_trigger_and_the_line(self):
        self.clio.reply(answer('Glad you read it.'))
        self.visit_and_wait(self.case())
        entry_id = self.whispered()

        self.line().click()

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.whisper()).to_have_count(0)
        self.wait_for_answer()
        request = self.clio.requests[0]
        self.assertEqual(request['trigger'], 'case-read-whisper')
        self.assertNotIn('message', request)
        # The line she whispered rides with it, as the owl's cycles do
        self.assert_events(request['events'], [(entry_id, self.case())])
        expect(self.page.locator('.clio__log')).to_contain_text('You follow the thread.')

    def test_a_second_case_read_in_the_visit_gets_nothing(self):
        self.visit_and_wait(self.case())
        self.whispered()
        self.whisper().get_by_role('button', name='Close').click()
        following = self.page.locator('.next-case__link').get_attribute('href')

        # The same case again, then the next one
        self.page.evaluate('window.scrollTo({top: 0, behavior: "instant"})')
        self.page.wait_for_timeout(400)
        self.read_to_the_end()
        self.assert_no_whisper()
        self.visit_and_wait(following)
        self.read_to_the_end()

        self.assert_no_whisper()

    def test_never_on_a_phone(self):
        self.new_page(color_scheme='dark', viewport={'width': 375, 'height': 812})
        self.HEIGHT = 812
        self.visit_and_wait(self.case())
        expect(self.owl()).to_have_attribute('data-mode', 'phone')

        self.read_to_the_end()

        self.assert_no_whisper()
        self.assertIsNone(self.spoke())

    def test_never_after_the_return_welcome(self):
        self.returning(2, self.case())
        expect(self.page.locator('.clio-balloon__text')).to_have_text('Visit 3.')
        self.page.locator('.clio-balloon').get_by_role('button', name='Close').click()

        self.read_to_the_end()

        self.assert_no_whisper()

    def test_never_after_the_welcome_the_chat_carried(self):
        self.clio.reply(answer('Welcome back.'))
        self.returning(2, self.case())
        # Opened before the owl's 1.5 s: the conversation carries the welcome
        self.open_chat()
        self.wait_for_answer()
        self.page.locator('[data-clio-close]').click()
        expect(self.page.locator('.clio__panel')).to_be_hidden()

        self.read_to_the_end()

        self.assert_no_whisper()

    def test_on_a_first_visit_not_before_the_visitor_scrolls(self):
        self.visit_and_wait(self.case())

        # The browser takes the page there (a restored scroll, a link to a fragment): not the visitor
        self.read_to_the_end(by_visitor=False)
        self.assert_no_whisper()
        # Then the visitor's own scrolling
        self.read_to_the_end()

        expect(self.whisper()).to_be_visible()

    def test_on_a_return_without_a_welcome_any_scroll_to_the_end_counts(self):
        # The fourth visit has no welcome of its own (welcome-visit-N is for 2, 3, 5…)
        self.returning(3, self.case())

        self.read_to_the_end(by_visitor=False)

        expect(self.whisper()).to_be_visible()

    def test_never_while_she_sleeps(self):
        self.visit_and_wait(self.case())
        self.open_chat()
        self.open_menu()
        self.menu().get_by_role('button', name='Send Clio to sleep').click()
        expect(self.owl()).to_be_hidden()

        self.read_to_the_end()

        self.assert_no_whisper()
        self.assertIsNone(self.spoke())

    def test_never_with_the_chat_open(self):
        self.visit_and_wait(self.case())
        self.open_chat()

        self.read_to_the_end()

        self.assert_no_whisper()
        self.assertIsNone(self.spoke())

    def test_with_no_room_it_is_not_shown_nor_counted(self):
        # On the fixed perch of a window 500 px high the whisper's one place, above her, reaches into the middle of
        # the view, where text being read is in the way (§6); a cover of text makes sure there is some
        self.HEIGHT = 500
        self.new_page(color_scheme='dark', viewport={'width': 1265, 'height': 500})
        self.context.add_init_script(
            """document.addEventListener('DOMContentLoaded', () => {
                const cover = document.createElement('p');
                cover.textContent = 'Some words being read. '.repeat(2000);
                cover.id = 'cover';
                cover.style.cssText = 'position: fixed; inset: 0; z-index: 1; margin: 0; overflow: hidden;';
                document.body.append(cover);
            });"""
        )
        self.visit_and_wait(self.case())
        expect(self.owl()).to_have_attribute('data-mode', 'fixed')

        self.read_to_the_end()
        self.assert_no_whisper()
        self.assertIsNone(self.spoke())

        # Room again, at the next scroll stop at the end of the case: it was not spent
        self.page.evaluate(
            "document.getElementById('cover').remove(); document.querySelector('main').style.visibility = 'hidden';"
            "window.dispatchEvent(new Event('scrollend'))"
        )
        expect(self.whisper()).to_be_visible()

    def test_with_reduced_motion_it_just_appears(self):
        self.new_page(color_scheme='dark', reduced_motion='reduce', viewport={'width': 1425, 'height': self.HEIGHT})
        self.visit_and_wait(self.case())

        self.whispered()

        self.assertEqual(self.whisper().evaluate('e => getComputedStyle(e).animationName'), 'none')

    def test_without_the_catalogs_whisper_nothing_shows(self):
        # An older catalog (before v8): neither the lines nor the trigger
        self.clio.catalog = (200, json.dumps(CATALOG))
        self.visit_and_wait(self.case())

        self.read_to_the_end()

        self.assert_no_whisper()
        self.assertIsNone(self.spoke())

    def test_without_the_trigger_the_lines_alone_show_nothing(self):
        # A click would send a trigger Clio refuses
        catalog = json.loads(json.dumps(WHISPER_CATALOG))
        catalog['entries'] = [entry for entry in catalog['entries'] if entry['id'] != 'case-read-whisper']
        self.clio.catalog = (200, json.dumps(catalog))
        self.visit_and_wait(self.case())

        self.read_to_the_end()

        self.assert_no_whisper()

    # Follow-ups after the review of story 16.8 (docs/design/clio-owl-experience.md §14)

    def new_tab(self, path):
        """Another tab of the same browser: its own session storage, the same local storage."""
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)
        self.visit_and_wait(path)

    def assert_only_the_question_was_sent(self):
        """Asks a question: it is the first request, so nothing (no returning-visitor turn) went before it."""
        self.ask('Hi')
        self.wait_for_answer()
        self.assertEqual([request.get('trigger', request.get('message')) for request in self.clio.requests], ['Hi'])

    def test_after_a_whisper_on_a_return_opening_the_chat_sends_no_returning_turn(self):
        # The fourth visit has no welcome balloon, but the returning-visitor turn waits for the chat to open
        self.returning(3, self.case())
        self.read_to_the_end(by_visitor=False)
        expect(self.whisper()).to_be_visible()
        self.whisper().get_by_role('button', name='Close').click()

        self.open_chat()

        self.assert_only_the_question_was_sent()

    def test_a_welcome_waiting_for_room_is_settled_by_a_whisper_that_fits(self):
        # A welcome too long for any place by her waits for a scroll stop with room; the one-line whisper fits
        catalog = json.loads(json.dumps(WHISPER_CATALOG))
        for entry in catalog['entries']:
            if entry['id'] == 'welcome-visit-3':
                entry['phrases']['en'] = 'Visit three, and a welcome far too long to fit anywhere by her. ' * 40
        self.clio.catalog = (200, json.dumps(catalog))
        self.returning(2, self.case())
        self.page.wait_for_timeout(2000)
        expect(self.page.locator('.clio-balloon')).to_have_count(0)

        self.read_to_the_end(by_visitor=False)
        expect(self.whisper()).to_be_visible()

        # The visit's message: the welcome no longer waits, and the chat does not carry it either
        self.assertIsNone(self.page.evaluate('JSON.parse(sessionStorage.getItem("clio-visit")).welcome'))
        self.whisper().get_by_role('button', name='Close').click()
        self.open_chat()
        self.assert_only_the_question_was_sent()

    def test_a_whisper_before_the_welcomes_turn_settles_it(self):
        # Time stands still but for run_for: the whisper's 1.2 s run out before the welcome's 1.5 s
        self.context.clock.install()
        self.context.clock.pause_at(datetime.now(UTC) + timedelta(seconds=5))
        self.returning(2, self.case())

        self.read_to_the_end(by_visitor=False)
        self.page.wait_for_function('stoppedAt.length > 0')
        self.page.clock.run_for(3000)

        expect(self.whisper()).to_be_visible()
        expect(self.page.locator('.clio-balloon')).to_have_count(1)
        self.whisper().get_by_role('button', name='Close').click()
        self.page.clock.run_for(2000)
        expect(self.page.locator('.clio-balloon')).to_have_count(0)
        self.open_chat()
        self.page.clock.resume()
        self.assert_only_the_question_was_sent()

    def test_with_memory_the_visits_other_tabs_stay_silent(self):
        # A fourth visit (no welcome balloon); the first tab keeps its returning-visitor turn for when the chat opens
        self.returning(3, self.case())
        first = self.page
        self.new_tab(self.case())
        self.read_to_the_end(by_visitor=False)
        expect(self.whisper()).to_be_visible()
        # The record marks the visit that spoke, by its number
        self.assertEqual(self.page.evaluate('JSON.parse(localStorage.getItem("clio-memory")).spoke'), 4)

        # A third tab of the same visit: no whisper
        self.new_tab(self.case())
        self.read_to_the_end(by_visitor=False)
        self.assert_no_whisper()
        # Nor the first tab's returning-visitor turn
        self.page = first
        self.open_chat()
        self.assert_only_the_question_was_sent()

    def test_without_memory_nothing_goes_to_local_storage(self):
        self.visit_and_wait(self.case())

        self.whispered()

        self.assertEqual(self.page.evaluate('Object.keys(localStorage).filter(key => key.startsWith("clio"))'), [])

    def test_not_while_a_question_could_not_be_sent(self):
        replies = {
            'a 429': (answer('Too many questions: wait a minute.', reason='rate_limited'), 429, {'Retry-After': '120'}),
            'Clio off': (answer('Clio is resting.', reason='disabled'), 200, {}),
        }
        for name, (body, status, headers) in replies.items():
            with self.subTest(name):
                self.new_page(color_scheme='dark', viewport={'width': 1425, 'height': self.HEIGHT})
                self.clio.reply(body, status, headers)
                self.visit_and_wait(self.case())
                self.open_chat()
                self.ask('Hi')
                expect(self.page.locator('.clio__send')).to_be_disabled()
                self.page.locator('[data-clio-close]').click()

                self.read_to_the_end()

                self.assert_no_whisper()
                self.assertIsNone(self.spoke())

    def test_a_429s_wait_carries_to_the_next_page(self):
        notice = answer('Too many questions: wait a minute.', reason='rate_limited')
        self.clio.reply(notice, 429, {'Retry-After': '120'})
        self.visit_and_wait(self.case())
        self.open_chat()
        self.ask('Hi')
        expect(self.page.locator('.clio__send')).to_be_disabled()
        self.page.locator('[data-clio-close]').click()

        self.visit_and_wait(self.case())
        self.read_to_the_end()

        self.assert_no_whisper()
        self.assertIsNone(self.spoke())

    def test_never_over_her_label(self):
        # A first visit: "> ask" is under her feet
        self.visit_and_wait(self.case())
        label = self.page.locator('[data-clio-owl-label]')

        self.whispered()

        expect(label).to_be_visible()
        self.assertFalse(overlap(self.whisper().bounding_box(), label.bounding_box()))

    def test_its_words_are_described_as_opening_the_chat(self):
        self.visit_and_wait(self.case())

        self.whispered()

        expect(self.line()).to_have_accessible_description('Opens the chat with Clio')
        expect(self.line()).to_have_attribute('aria-describedby', 'clio-balloon-opens')
        self.assertIsNone(self.line().get_attribute('aria-description'))
        # Read by a screen reader, never seen
        self.assertEqual(self.page.locator('#clio-balloon-opens').evaluate('e => e.getBoundingClientRect().width'), 1)

    def test_never_over_a_balloon_the_visitor_just_caused(self):
        self.visit_and_wait(self.case())
        self.read_to_the_end()
        # Within the whisper's 1.2 s, the visitor changes the theme and Clio protests
        self.page.evaluate('clio.balloon("theme-protest", document.querySelector(".site-theme"))')

        self.assert_no_whisper()
        expect(self.page.locator('.clio-balloon__text')).to_have_text('I prefer the dark.')
        self.assertIsNone(self.spoke())

        # The next scroll stop, the protest gone (with Escape: its × would give the focus back to the theme button, up
        # in the header, and scroll there): the whisper
        self.page.keyboard.press('Escape')
        expect(self.page.locator('.clio-balloon')).to_have_count(0)
        self.page.evaluate("window.dispatchEvent(new Event('scrollend'))")
        expect(self.whisper()).to_be_visible()


SELECT = """element => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const selection = getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
}"""


class ClioReadingContextTests(ClioBrowserTestCase):
    """Story 16.7 (FR88, FR89): Clio knows what the visitor is reading.

    A case card's "> ask clio", "ask Clio" by text selected in a case or a post, and "ask clio" on a post's code
    blocks open the chat with a suggested question in the field and the reading context pending above it; the next
    question carries it as section and fragment (static/js/clio-ask.js, clio.askAbout in static/js/clio.js).
    """

    def card_button(self):
        return self.page.locator('.clio-ask--card').first

    def selection_button(self):
        return self.page.locator('.clio-ask--selection')

    def chip(self):
        return self.page.locator('[data-clio-context-label]')

    def input(self):
        return self.page.locator('.clio__input')

    def visit_started(self, path):
        self.visit(path)
        expect(self.page.locator('[data-clio]')).to_have_attribute('data-started', '')
        self.page.evaluate('clio.ready')

    def select(self, locator):
        locator.evaluate(SELECT)

    def case(self, slug='this-site'):
        return reverse_in('en', 'main:case-detail', slug=slug)

    def post_with(self, body, slug='reading'):
        post = create_post('Reading', body_en=body, slug=slug)
        return reverse_in('en', 'blog:post-detail', slug=post.slug)

    def send(self):
        self.input().press('Enter')

    def test_a_case_card_opens_the_chat_about_its_case(self):
        self.visit_started(reverse_in('en', 'main:index'))
        title = self.page.locator('.case-card__title').first.text_content()
        expect(self.card_button()).to_be_visible()
        expect(self.card_button()).to_have_accessible_name(re.compile(rf'^ask clio\s*:\s*{re.escape(title)}$'))
        expect(self.card_button()).to_have_attribute('aria-haspopup', 'dialog')
        expect(self.card_button()).to_have_attribute('aria-controls', 'clio-panel')

        self.card_button().click()

        # The panel opens with the suggested question in the field, selected, and the case above it; nothing is sent
        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.chip()).to_have_text(f'about: {title}')
        expect(self.input()).to_be_focused()
        question = 'What was this case about, and how did he solve it?'
        expect(self.input()).to_have_value(question)
        self.assertEqual(self.input().evaluate('e => [e.selectionStart, e.selectionEnd]'), [0, len(question)])
        expect(self.input()).to_have_accessible_description(f'about: {title}')
        self.page.wait_for_timeout(300)
        self.assertEqual(self.clio.requests, [])

        self.send()
        self.wait_for_answer()

        request = self.clio.requests[0]
        self.assertEqual(request['message'], question)
        self.assertEqual(request['section'], title)
        self.assertNotIn('fragment', request)
        # The context went with that question: gone from above the field, kept as a label on the visitor's line
        expect(self.chip()).to_be_hidden()
        expect(self.page.locator('.clio__message--user .clio__about')).to_have_text(f'about: {title}')
        self.ask('And then?')
        self.wait_for_answer(2)
        self.assertNotIn('section', self.clio.requests[1])

        # Its label stays with the conversation from page to page, the context does not
        self.visit_started(reverse_in('en', 'main:cv'))
        expect(self.page.locator('.clio__message--user .clio__about')).to_have_text(f'about: {title}')
        expect(self.chip()).to_be_hidden()
        self.assertNotIn(title, self.page.evaluate('JSON.stringify(localStorage)'))

    def test_a_keyboard_user_tabs_to_a_cards_button_and_opens_the_chat(self):
        self.visit_started(reverse_in('en', 'main:index'))
        self.page.locator('.case-card .text-link').first.focus()

        for _ in range(10):
            self.page.keyboard.press('Tab')
            if self.page.evaluate('document.activeElement.classList.contains("clio-ask--card")'):
                break
        expect(self.card_button()).to_be_focused()
        outline = self.card_button().evaluate('e => getComputedStyle(e).outlineStyle')
        self.assertEqual(outline, 'solid')
        self.page.keyboard.press('Enter')

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(self.input()).to_be_focused()
        expect(self.input()).to_have_value('What was this case about, and how did he solve it?')

    def test_selected_text_in_a_case_block_is_the_fragment_and_its_heading_the_section(self):
        self.visit_started(self.case())
        block = self.page.locator('.case-block').first
        paragraph = block.locator('p').first
        words = paragraph.text_content().strip()
        heading = block.locator('h2').evaluate('e => e.textContent.replace(/\\s+/g, " ").trim()')

        self.select(paragraph)

        button = self.selection_button()
        expect(button).to_be_visible()
        expect(button).to_have_text('ask Clio')
        expect(button).to_have_accessible_name('Ask Clio about the selected text')
        # Right after the selected block in the DOM, so Tab reaches it, and by the selection on the screen
        self.assertTrue(button.evaluate('e => e.previousElementSibling.classList.contains("case-block__content")'))
        selected = paragraph.bounding_box()
        box = button.bounding_box()
        self.assertLess(abs(box['y'] - (selected['y'] + selected['height'])), 40)

        button.click()

        expect(self.page.locator('.clio__panel')).to_be_visible()
        expect(button).to_be_hidden()
        expect(self.chip()).to_contain_text('about: “')
        expect(self.input()).to_have_value('Can you explain this part?')
        self.send()
        self.wait_for_answer()
        request = self.clio.requests[0]
        self.assertEqual(request['fragment'], words[:499].rstrip() + '…' if len(words) > 500 else words)
        self.assertEqual(request['section'], heading)

    def test_a_keyboard_reaches_the_selection_button_with_tab(self):
        self.visit_started(self.case())
        paragraph = self.page.locator('.case-block p').first
        paragraph.scroll_into_view_if_needed()
        # Selected as a visitor does, dragging the pointer over its first line
        box = paragraph.bounding_box()
        self.page.mouse.move(box['x'] + 2, box['y'] + 8)
        self.page.mouse.down()
        self.page.mouse.move(box['x'] + box['width'] / 2, box['y'] + 8, steps=5)
        self.page.mouse.up()
        expect(self.selection_button()).to_be_visible()

        # The click focused the page's main (tabindex -1), from where Tab would start at its top: it goes to the button
        self.page.keyboard.press('Tab')

        expect(self.selection_button()).to_be_focused()
        self.page.keyboard.press('Enter')
        expect(self.input()).to_have_value('Can you explain this part?')
        expect(self.chip()).to_be_visible()

    def test_no_button_for_text_outside_what_is_read(self):
        self.visit_started(self.case())
        places = [
            self.page.locator('footer p').first,
            self.page.locator('.breadcrumb').first,
            # The case's head is not one of its blocks
            self.page.locator('.case-hero__title'),
        ]
        for place in places:
            with self.subTest(place=place):
                self.select(place)
                self.page.wait_for_timeout(400)
                expect(self.selection_button()).to_be_hidden()
        # Across two blocks, it is not wholly inside one
        self.page.evaluate("""() => {
            const blocks = document.querySelectorAll('.case-block p');
            const range = document.createRange();
            range.setStart(blocks[0].firstChild, 0);
            range.setEnd(blocks[1].firstChild, 3);
            getSelection().removeAllRanges();
            getSelection().addRange(range);
        }""")
        self.page.wait_for_timeout(400)
        expect(self.selection_button()).to_be_hidden()

        # Nor in a form's field
        self.visit_started(reverse_in('en', 'main:contact'))
        self.select(self.page.locator('form label').first)
        self.page.wait_for_timeout(400)
        expect(self.selection_button()).to_be_hidden()

    def test_the_selection_button_goes_with_the_selection_and_on_escape(self):
        self.visit_started(self.case())
        paragraph = self.page.locator('.case-block p').first

        self.select(paragraph)
        expect(self.selection_button()).to_be_visible()
        self.page.evaluate('getSelection().removeAllRanges()')
        expect(self.selection_button()).to_be_hidden()

        self.select(paragraph)
        expect(self.selection_button()).to_be_visible()
        self.page.keyboard.press('Escape')
        expect(self.selection_button()).to_be_hidden()
        # Hidden, it is out of the text
        expect(self.selection_button()).to_have_count(0)

    def test_escape_on_the_focused_selection_button_gives_the_focus_to_the_page(self):
        self.visit_started(self.case())
        self.select(self.page.locator('.case-block p').first)
        expect(self.selection_button()).to_be_visible()
        self.selection_button().focus()

        self.page.keyboard.press('Escape')

        expect(self.selection_button()).to_have_count(0)
        expect(self.page.locator('main')).to_be_focused()

    def test_a_triple_click_on_a_case_blocks_last_paragraph_gets_the_button(self):
        self.visit_started(self.case())
        block = self.page.locator('.case-block').first
        paragraph = block.locator('p').last
        paragraph.scroll_into_view_if_needed()

        paragraph.click(click_count=3)

        button = self.selection_button()
        expect(button).to_be_visible()
        self.assertTrue(
            button.evaluate(
                '(e, block) => e.parentElement === block && e.previousElementSibling.matches(".case-block__content")',
                block.element_handle(),
            )
        )
        button.click()
        self.send()
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[0]['fragment'], paragraph.text_content().strip())

    def test_a_selection_across_a_code_block_gets_the_button(self):
        self.visit_started(self.post_with('## Part\n\nBefore the code.\n\n```\nprint(1)\n```\n\nAfter the code.\n'))
        self.page.evaluate("""() => {
            const paragraphs = document.querySelectorAll('.post__content p');
            const range = document.createRange();
            range.setStart(paragraphs[0].firstChild, 0);
            range.setEnd(paragraphs[1].firstChild, 5);
            getSelection().removeAllRanges();
            getSelection().addRange(range);
        }""")

        expect(self.selection_button()).to_be_visible()

    def test_a_code_block_is_the_fragment(self):
        code = 'def add(a, b):\n    return a + b'
        path = self.post_with(f'## Adding\n\nSome words.\n\n```python\n{code}\n```\n')
        self.visit_started(path)
        button = self.page.locator('.clio-ask--code')
        expect(button).to_be_visible()
        expect(button).to_have_text('ask clio')
        expect(button).to_have_accessible_name('Ask Clio about this code')

        # Room is kept under the code for it: it covers no code
        self.assertFalse(overlap(button.bounding_box(), self.page.locator('.post__content pre').bounding_box()))
        button.click()

        expect(self.input()).to_be_focused()
        expect(self.input()).to_have_value('What does this code do?')
        self.send()
        self.wait_for_answer()
        request = self.clio.requests[0]
        self.assertEqual(request['fragment'], code)
        self.assertEqual(request['section'], 'Adding')

    def test_a_long_selection_is_capped(self):
        words = ' '.join(['word'] * 400)
        self.visit_started(self.post_with(words))

        self.select(self.page.locator('.post__content p').first)
        self.selection_button().click()
        self.send()
        self.wait_for_answer()

        fragment = self.clio.requests[0]['fragment']
        self.assertEqual(len(fragment), 500)
        self.assertTrue(fragment.endswith('…'))
        # Before any heading of the body there is no section
        self.assertNotIn('section', self.clio.requests[0])

    def test_the_context_is_cleaned_and_kept_within_the_visitors_text(self):
        self.visit_started(self.case())
        title = self.page.evaluate('document.querySelector("main h1").textContent.trim()')
        self.page.evaluate(
            'clio.askAbout({section: "A\\tlong\\nsection\\u200b " + "x".repeat(200), '
            'fragment: "one\\r\\ntwo\\tthree\\u0007\\u200b\\u2028four\\u2029" + "y".repeat(600), question: "Q"})'
        )
        expect(self.input()).to_have_value('Q')
        message = 'm' * 1000
        self.input().fill(message)
        self.send()
        self.wait_for_answer()

        request = self.clio.requests[0]
        self.assertEqual(len(request['section']), 120)
        self.assertTrue(request['section'].startswith('A long section x'))
        self.assertTrue(request['section'].endswith('…'))
        self.assertTrue(request['fragment'].startswith('one\ntwo three\nfour\n' + 'y'))
        self.assertNotRegex(request['fragment'], '[\u2028\u2029]')
        self.assertTrue(request['fragment'].endswith('…'))
        total = len(request['message']) + len(request['page_title']) + len(request['section'])
        self.assertEqual(request['page_title'], title)
        self.assertEqual(total + len(request['fragment']), 1500)

    def test_a_trigger_turn_never_carries_the_context_and_leaves_it_pending(self):
        self.visit_started(reverse_in('en', 'main:index'))
        title = self.page.locator('.case-card__title').first.text_content()
        self.card_button().click()

        # The owl's first click
        self.page.evaluate('clio.trigger("owl-first-click")')
        self.wait_for_answer()

        self.assertEqual(self.clio.requests[0]['trigger'], 'owl-first-click')
        self.assertNotIn('section', self.clio.requests[0])
        self.assertNotIn('fragment', self.clio.requests[0])
        expect(self.chip()).to_have_text(f'about: {title}')
        self.ask('So?')
        self.wait_for_answer(2)
        self.assertEqual(self.clio.requests[1]['section'], title)

    def test_a_refused_context_is_sent_again_without_it(self):
        self.visit_started(reverse_in('en', 'main:index'))
        self.page.evaluate('clio.say("example-significant")')
        self.card_button().click()
        self.clio.reply({'section': ['Not this.']}, status=400)

        self.send()
        self.wait_for_answer()

        first, second = self.clio.requests
        self.assertIn('section', first)
        self.assertNotIn('section', second)
        self.assertEqual(first['message'], second['message'])
        # What Clio said rides with the retry, as it would have with the question
        self.assert_events(second['events'], [('example-significant', '/en/')])
        expect(self.last_answer()).to_have_text('Hello.')

    def test_a_second_refusal_is_the_usual_error(self):
        self.visit_started(reverse_in('en', 'main:index'))
        self.card_button().click()
        self.clio.reply({'section': ['Not this.']}, status=400)
        self.clio.reply({'detail': 'Bad request.'}, status=400)

        self.send()

        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        self.assertEqual(len(self.clio.requests), 2)

    def test_a_question_without_an_answer_keeps_its_context_for_the_next_try(self):
        self.visit_started(reverse_in('en', 'main:index'))
        title = self.page.locator('.case-card__title').first.text_content()
        self.card_button().click()
        self.clio.fail()

        self.send()

        expect(self.page.locator('.clio__message--error')).to_have_count(1)
        expect(self.chip()).to_have_text(f'about: {title}')
        self.ask('Again?')
        self.wait_for_answer()
        self.assertEqual(self.clio.requests[-1]['section'], title)
        expect(self.chip()).to_be_hidden()

    def test_a_draft_in_the_field_is_never_replaced(self):
        self.visit_started(reverse_in('en', 'main:index'))
        title = self.page.locator('.case-card__title').first.text_content()
        self.open_chat()
        self.input().fill('My own question')

        self.card_button().click()

        expect(self.chip()).to_have_text(f'about: {title}')
        expect(self.input()).to_have_value('My own question')

    def test_a_page_left_for_the_history_cache_drops_the_context(self):
        self.visit_started(reverse_in('en', 'main:index'))
        self.card_button().click()

        self.page.evaluate(
            '() => { dispatchEvent(new PageTransitionEvent("pagehide", {persisted: true}));'
            ' dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true})); }'
        )

        expect(self.chip()).to_be_hidden()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertNotIn('section', self.clio.requests[0])

    def test_the_context_can_be_dropped(self):
        self.visit_started(reverse_in('en', 'main:index'))

        # Its ×
        self.card_button().click()
        self.page.locator('.clio__context').get_by_role('button', name='Don’t send this with the question').click()
        expect(self.chip()).to_be_hidden()
        expect(self.input()).to_be_focused()
        self.send()
        self.wait_for_answer()
        self.assertNotIn('section', self.clio.requests[0])

        # "New conversation"
        self.card_button().click()
        self.new_conversation()
        expect(self.chip()).to_be_hidden()
        self.ask('Hi')
        self.wait_for_answer()
        self.assertNotIn('section', self.clio.requests[1])

        # Leaving the page
        self.card_button().click()
        self.visit_started(reverse_in('en', 'main:cv'))
        expect(self.chip()).to_be_hidden()
        self.ask('Hi')
        self.wait_for_answer(2)
        self.assertNotIn('section', self.clio.requests[2])

    def test_an_entry_point_never_sends_the_returning_visitor_turn(self):
        self.visit(reverse_in('en', 'main:index'))
        self.page.evaluate(
            '([id]) => localStorage.setItem("clio-memory", JSON.stringify('
            '{conversationId: id, visits: 1, last: new Date(Date.now() - 2 * 864e5).toISOString()}))',
            [CONVERSATION],
        )
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.route(API_URL, self.clio.handle)
        self.page.route(CATALOG_URL, self.clio.handle_catalog)
        self.visit_started(reverse_in('en', 'main:index'))

        self.card_button().click()

        expect(self.input()).to_be_focused()
        self.page.wait_for_timeout(300)
        self.assertEqual(self.clio.requests, [])

    def test_while_clio_sleeps_only_the_selection_has_no_button(self):
        self.visit_started(self.post_with('## Part\n\nSome words to read.\n\n```\nprint(1)\n```\n'))
        self.open_chat()
        self.page.locator('[data-clio-menu-button]').click()
        self.menu().get_by_role('button', name='Send Clio to sleep').click()

        self.select(self.page.locator('.post__content p').first)
        self.page.wait_for_timeout(400)
        expect(self.selection_button()).to_be_hidden()

        # The code block's button still opens the chat
        self.page.locator('.clio-ask--code').click()
        expect(self.input()).to_have_value('What does this code do?')

    def test_on_spanish_pages_the_words_are_spanish(self):
        self.visit_started(reverse_in('es', 'main:index'))
        title = self.page.locator('.case-card__title').first.text_content()
        expect(self.card_button()).to_have_text(f'> pregúntale a clio: {title}')

        self.card_button().click()

        expect(self.chip()).to_have_text(f'sobre: {title}')
        expect(self.input()).to_have_value('¿De qué trata este caso y cómo lo resolvió?')
        drop = self.page.locator('.clio__context').get_by_role('button')
        expect(drop).to_have_accessible_name('No enviar esto con la pregunta')

    @override_settings(CLIO_URL='')
    def test_nothing_without_clio(self):
        self.visit(reverse_in('en', 'main:index'))

        self.assertEqual(self.page.locator('.clio-ask').count(), 0)

    def test_nothing_without_javascript(self):
        self.new_page(java_script_enabled=False)
        self.visit(reverse_in('en', 'main:index'))

        self.assertGreater(self.page.locator('.clio-ask--card').count(), 0)
        expect(self.page.locator('.clio-ask--card').first).to_be_hidden()
