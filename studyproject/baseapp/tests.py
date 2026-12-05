import os
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from baseapp.models import ClassSession, Listing, Room, User


class SiteRenderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo')

    def test_main_pages_render(self):
        room = Room.objects.get(module_code='COS1511')
        session = room.classes.get(kind=ClassSession.TUTOR)
        listing = Listing.objects.get(title='Intro to Python textbook')
        urls = [
            '/',
            '/login/',
            '/register/',
            '/topics/',
            '/activity/',
            '/teammates/',
            '/market/',
            f'/room/{room.id}/',
            f'/room/{room.id}/tutor/{session.id}/',
            f'/profile/{room.host_id}/',
            f'/market/{listing.id}/',
            '/api/',
            '/api/rooms/',
            f'/api/rooms/{room.id}',
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertNotContains(response, '#2A0944', html=False)

    def test_home_has_no_emoji(self):
        response = self.client.get('/')
        body = response.content.decode()
        for mark in ['👋', '✨', '🚀', '🔥']:
            self.assertNotIn(mark, body)

    def test_tutor_demo_without_key(self):
        user = User.objects.get(email='thandi@studychommie.test')
        self.client.force_login(user)
        room = Room.objects.get(module_code='COS1511')
        session = room.classes.get(kind=ClassSession.TUTOR)
        url = f'/room/{room.id}/tutor/{session.id}/'
        with patch.dict(os.environ, {'OPENAI_API_KEY': ''}):
            response = self.client.post(url, {'question': 'How does a for loop work?'})
        self.assertEqual(response.status_code, 302)
        page = self.client.get(url)
        self.assertContains(page, 'Demo answer')
        self.assertContains(page, 'Prepared example')

    def test_listing_form_has_no_payment_fields(self):
        user = User.objects.get(email='aisha@studychommie.test')
        self.client.force_login(user)
        response = self.client.get('/market/new/')
        html = response.content.decode().lower()
        for word in ['card number', 'cvv', 'cvc', 'credit card', 'checkout']:
            self.assertNotIn(word, html)
        self.assertContains(response, 'Price in rands')
        self.assertContains(response, 'card details')
