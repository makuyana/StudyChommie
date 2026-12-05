import os
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from baseapp.models import AiClassroom, ClassSession, Listing, Room, User


class SiteRenderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo')

    def test_main_pages_render(self):
        room = Room.objects.get(name='COS1511 Intro to Programming', is_ai=False)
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
        room = Room.objects.get(name='COS1511 Intro to Programming', is_ai=False)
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


class AiClassroomTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo')

    def test_ai_classes_are_visible(self):
        home = self.client.get('/')
        self.assertContains(home, 'AI classes')
        self.assertContains(home, 'Tutor host')
        listing = self.client.get('/ai/')
        self.assertContains(listing, 'COS1511')
        self.assertContains(listing, 'Intro to Programming')
        classroom = AiClassroom.objects.get(module_code='COS1511')
        detail = self.client.get(f'/ai/{classroom.id}/')
        self.assertContains(detail, 'Demo course')
        self.assertContains(detail, 'Monday')
        lesson = classroom.lessons.order_by('day_index').first()
        lesson_page = self.client.get(f'/ai/{classroom.id}/lesson/{lesson.id}/')
        self.assertContains(lesson_page, lesson.title)
        self.assertContains(lesson_page, 'Worked example')
        test = self.client.get(f'/ai/{classroom.id}/test/1/')
        self.assertContains(test, 'Multiple choice')
        board = self.client.get(f'/ai/{classroom.id}/board/')
        self.assertContains(board, 'Lerato Dlamini')
        self.assertContains(board, 'Thandi Mokoena')
        self.assertContains(board, 'Leaderboard')

    def test_test_is_marked_without_a_key(self):
        user = User.objects.get(email='thandi@studychommie.test')
        self.client.force_login(user)
        classroom = AiClassroom.objects.get(module_code='COS1511')
        test = classroom.tests.get(number=1)
        payload = {}
        for question in test.questions.all():
            if question.kind == 'mcq':
                payload[f'q-{question.id}'] = question.answer_key
            elif question.kind == 'short':
                payload[f'q-{question.id}'] = question.answer_key
            else:
                payload[f'q-{question.id}'] = 'def running_total(values):\n    total = 0\n    return total'
        with patch.dict(os.environ, {'OPENAI_API_KEY': ''}):
            response = self.client.post(f'/ai/{classroom.id}/test/1/', payload)
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response['Location'])
        self.assertContains(page, '21')
        self.assertContains(page, 'Demo mark')

    def test_opening_a_class_without_a_key_uses_a_prepared_plan(self):
        user = User.objects.get(email='thandi@studychommie.test')
        self.client.force_login(user)
        with patch.dict(os.environ, {'OPENAI_API_KEY': ''}):
            response = self.client.post(
                '/ai/new/',
                {
                    'module_code': 'STA1501',
                    'module_name': 'Descriptive statistics',
                    'school': 'University of South Africa',
                    'syllabus': 'Mean and median\nSpread\nGraphs',
                    'exam_format': 'One hour. Short questions, then one longer interpretation.',
                    'books': 'Intro stats, chapters 1 and 2',
                },
            )
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response['Location'])
        self.assertContains(page, 'Demo course')
        self.assertContains(page, 'Monday')
        self.assertContains(page, 'Test 1')
