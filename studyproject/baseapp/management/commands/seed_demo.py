import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from baseapp.classroom_ai import COS_BOOKS, COS_EXAM, COS_SYLLABUS, demo_plan, open_classroom
from baseapp.models import (
    AiClassroom,
    ClassSession,
    LessonCompletion,
    Listing,
    ListingPhoto,
    Message,
    Room,
    Share,
    TeammateCall,
    TestAttempt,
    Topic,
    TutorExchange,
    User,
)
from baseapp.tutor import canned_answer

DEMO_PASSWORD = 'Chommie-demo-2026'


class Command(BaseCommand):
    help = 'Create a demo room, a tutor class, shared files and marketplace listings.'

    def handle(self, *args, **options):
        users = self._users()
        topics = {
            'programming': Topic.objects.get_or_create(name='Intro to Programming')[0],
            'law': Topic.objects.get_or_create(name='Commercial Law')[0],
            'maths': Topic.objects.get_or_create(name='Calculus')[0],
        }
        programming = self._room(
            host=users['thandi'],
            topic=topics['programming'],
            name='COS1511 Intro to Programming',
            module_code='COS1511',
            school='University of South Africa',
            description=(
                'A room for Unisa COS1511. Drop past papers, host a Saturday class, '
                'and ask the tutor about variables, loops and functions.'
            ),
            members=[users['thandi'], users['lerato'], users['sipho']],
        )
        law = self._room(
            host=users['sipho'],
            topic=topics['law'],
            name='Commercial Law Saturday group',
            module_code='LAWS1012',
            school='University of the Witwatersrand',
            description='Wits commercial law students comparing problem questions.',
            members=[users['sipho'], users['aisha']],
        )
        maths = self._room(
            host=users['lerato'],
            topic=topics['maths'],
            name='MAM1000W problem sets',
            module_code='MAM1000W',
            school='University of Cape Town',
            description='First-year calculus at UCT. We work the weekly problem set together.',
            members=[users['lerato'], users['thandi']],
        )

        now = timezone.now()
        self._message(programming, users['lerato'], 'Did question 3 on the loop trace click for anyone?', hours=30)
        self._message(
            programming,
            users['thandi'],
            'Walk it on paper. total starts at 0, then the prints are 0, 1, 3 and 6.',
            hours=26,
        )
        self._message(programming, users['sipho'], 'I will bring my function notes to Saturday.', hours=8)
        self._message(law, users['sipho'], 'Bringing the offer and acceptance problem from tutorial 4.', hours=20)
        self._message(maths, users['lerato'], 'Problem sheet 6, question 2 is the one I want to redo.', hours=12)

        start = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        later = (now + timedelta(days=2)).replace(hour=14, minute=0, second=0, microsecond=0)
        tutor = ClassSession.objects.get_or_create(
            room=programming,
            title='Tutor class: variables, loops and functions',
            defaults={
                'host': users['thandi'],
                'starts_at': start,
                'kind': ClassSession.TUTOR,
                'content': 'Ask a question about the module. Prepared examples stand in when no API key is set.',
            },
        )[0]
        ClassSession.objects.get_or_create(
            room=programming,
            title='Saturday revision',
            defaults={
                'host': users['thandi'],
                'starts_at': later,
                'kind': ClassSession.LINK,
                'meeting_link': 'https://meet.example.com/cos1511-saturday',
            },
        )
        ClassSession.objects.get_or_create(
            room=law,
            title='Offer and acceptance, in the room',
            defaults={
                'host': users['sipho'],
                'starts_at': later,
                'kind': ClassSession.IN_ROOM,
                'content': 'We will read one problem aloud and write the issue, rule and application on the thread.',
            },
        )

        question = 'How does a for loop keep a running total?'
        TutorExchange.objects.get_or_create(
            room=programming,
            session=tutor,
            user=users['lerato'],
            question=question,
            defaults={'answer': canned_answer(question), 'source': TutorExchange.DEMO},
        )

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self._shares(folder, programming, users)
            self._listings(folder, users)

        TeammateCall.objects.get_or_create(
            user=users['thandi'],
            title='Need two people for a COS1511 Python project',
            defaults={
                'course': 'Intro to Programming',
                'school': 'University of South Africa',
                'detail': 'A small campus timetable tool. I can do the Python. Looking for someone on the interface and someone to write the tests.',
            },
        )
        TeammateCall.objects.get_or_create(
            user=users['aisha'],
            title='Mechanical design project needs a second pair of eyes',
            defaults={
                'course': 'Mechanical Engineering',
                'school': 'University of Pretoria',
                'detail': 'First prototype sketches are done. I need someone who will check the calculations and sit in on one evening call a week.',
            },
        )

        self._seed_ai(users)

        self.stdout.write(self.style.SUCCESS('Demo data is ready.'))
        self.stdout.write(f'Log in with thandi@studychommie.test and password {DEMO_PASSWORD}')
        self.stdout.write('The same password works for lerato@, sipho@ and aisha@studychommie.test')

    def _seed_ai(self, users):
        if AiClassroom.objects.filter(module_code='COS1511', module_name='Intro to Programming').exists():
            return
        spec = {
            'module_code': 'COS1511',
            'module_name': 'Intro to Programming',
            'school': 'University of South Africa',
            'syllabus': COS_SYLLABUS,
            'exam_format': COS_EXAM,
            'books': COS_BOOKS,
        }
        classroom = open_classroom(users['thandi'], spec, demo_plan(spec), AiClassroom.DEMO)
        classroom.room.name = 'COS1511 tutor week'
        classroom.room.save(update_fields=['name'])
        classroom.room.participants.add(users['lerato'], users['sipho'], users['aisha'])
        lessons = list(classroom.lessons.order_by('day_index'))
        finished = {
            'thandi': 5,
            'lerato': 4,
            'aisha': 3,
            'sipho': 2,
        }
        for key, count in finished.items():
            for lesson in lessons[:count]:
                LessonCompletion.objects.get_or_create(lesson=lesson, user=users[key])
        tests = list(classroom.tests.order_by('number'))
        marks = {
            'lerato': (Decimal('24'), Decimal('20')),
            'thandi': (Decimal('18'), Decimal('22')),
            'aisha': (Decimal('16'), Decimal('10')),
            'sipho': (Decimal('12'), Decimal('14')),
        }
        for key, pair in marks.items():
            for test, score in zip(tests, pair):
                TestAttempt.objects.create(
                    test=test,
                    user=users[key],
                    score=score,
                    max_score=Decimal(test.max_score),
                    source=AiClassroom.DEMO,
                )

    def _users(self):
        specs = [
            ('thandi', 'Thandi Mokoena', 'thandi@studychommie.test', 'University of South Africa', 'Intro to Programming', 'Second year at Unisa, working through COS1511 with anyone in the same module.'),
            ('lerato', 'Lerato Dlamini', 'lerato@studychommie.test', 'University of Cape Town', 'Computer Science', 'Computer science at UCT. I like explaining a loop out loud until it sticks.'),
            ('sipho', 'Sipho Ndlovu', 'sipho@studychommie.test', 'University of the Witwatersrand', 'BCom Law', 'BCom Law at Wits. I join the programming room when the reading gets heavy.'),
            ('aisha', 'Aisha Patel', 'aisha@studychommie.test', 'University of Pretoria', 'Mechanical Engineering', 'Mechanical engineering at UP. Selling last year\'s textbooks before the new semester.'),
        ]
        people = {}
        for username, name, email, school, course, bio in specs:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    'username': username,
                    'name': name,
                    'school': school,
                    'course': course,
                    'bio': bio,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            people[username] = user
        return people

    def _room(self, host, topic, name, module_code, school, description, members):
        room, _created = Room.objects.get_or_create(
            module_code=module_code,
            name=name,
            defaults={
                'host': host,
                'topic': topic,
                'school': school,
                'description': description,
            },
        )
        room.participants.add(*members)
        return room

    def _message(self, room, user, body, hours):
        message, created = Message.objects.get_or_create(room=room, user=user, body=body)
        if created:
            stamp = timezone.now() - timedelta(hours=hours)
            Message.objects.filter(pk=message.pk).update(created=stamp, updated=stamp)

    def _shares(self, folder, room, users):
        paper = folder / 'COS1511-loop-trace.pdf'
        _write_pdf(
            paper,
            [
                'COS1511 Intro to Programming',
                'Practice question, written for this demo',
                '',
                'Question 1',
                'What does this program print?',
                '',
                'total = 0',
                'for i in range(4):',
                '    total = total + i',
                '    print(total)',
                '',
                'Write the four numbers, in order.',
            ],
        )
        notes = folder / 'functions-notes.txt'
        notes.write_text(
            'Functions\n\n'
            'def greet(name):\n'
            '    return "Hello " + name\n\n'
            'A parameter is the name in the definition. The argument is the value you pass in.\n'
            'return sends a value back. No return means None.\n',
            encoding='utf-8',
        )
        code = folder / 'running_total.py'
        code.write_text(
            'def running_total(values):\n'
            '    total = 0\n'
            '    for value in values:\n'
            '        total = total + value\n'
            '        print(total)\n'
            '    return total\n',
            encoding='utf-8',
        )
        specs = [
            (Share.PAPER, 'COS1511 loop trace practice', 'A short practice question for the Saturday class.', paper, '', users['thandi']),
            (Share.NOTES, 'Function notes from Tuesday', 'One page on parameters, arguments and return.', notes, '', users['sipho']),
            (Share.CODE, 'running_total.py', 'The example we walked in class.', code, '', users['lerato']),
            (Share.PROJECT, 'Campus timetable project', 'Demo link for the teammates post. Not a live product.', None, 'https://github.com/example/campus-timetable', users['thandi']),
        ]
        for kind, title, description, path, link, user in specs:
            share, _created = Share.objects.get_or_create(
                room=room,
                title=title,
                defaults={
                    'user': user,
                    'kind': kind,
                    'description': description,
                    'link': link,
                },
            )
            if path and not share.file:
                with path.open('rb') as handle:
                    share.file.save(path.name, File(handle), save=True)

    def _listings(self, folder, users):
        book = folder / 'python-book.jpg'
        calc = folder / 'calculator.jpg'
        notes = folder / 'law-notes.jpg'
        _book_photo(book, (232, 220, 196), (214, 243, 74))
        _device_photo(calc)
        _stack_photo(notes)
        specs = [
            (users['aisha'], 'Intro to Python textbook', 'Demo listing. A first-year Python book, some pencil in the margins.', '220.00', Listing.GOOD, 'aisha@studychommie.test', book),
            (users['thandi'], 'Casio fx-82ZA calculator', 'Demo listing. Works, cover is scuffed.', '180.00', Listing.GOOD, 'WhatsApp 071 000 0142', calc),
            (users['sipho'], 'Commercial law notes bundle', 'Demo listing. Printed notes from last semester, stapled.', '60.00', Listing.FAIR, 'sipho@studychommie.test', notes),
        ]
        for seller, title, description, price, condition, contact, photo in specs:
            listing, _created = Listing.objects.get_or_create(
                seller=seller,
                title=title,
                defaults={
                    'description': description,
                    'price': price,
                    'condition': condition,
                    'contact': contact,
                },
            )
            if not listing.photos.exists():
                shot = ListingPhoto(listing=listing)
                with photo.open('rb') as handle:
                    shot.image.save(photo.name, File(handle), save=True)


def _write_pdf(path, lines):
    def esc(value):
        return value.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')

    ops = ['BT /F1 11 Tf 64 750 Td 15 TL']
    for index, line in enumerate(lines[:40]):
        if index:
            ops.append('T*')
        ops.append(f'({esc(line)}) Tj')
    ops.append('ET')
    stream = '\n'.join(ops).encode('latin-1', 'replace')
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
        b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    out = bytearray(b'%PDF-1.4\n')
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f'{number} 0 obj\n'.encode() + obj + b'\nendobj\n'
    xref = len(out)
    out += f'xref\n0 {len(objects) + 1}\n'.encode()
    out += b'0000000000 65535 f \n'
    for offset in offsets:
        out += f'{offset:010d} 00000 n \n'.encode()
    out += (
        f'trailer<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF'.encode()
    )
    path.write_bytes(out)


def _book_photo(path, cover, band):
    image = Image.new('RGB', (960, 720), (250, 250, 250))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((180, 64, 800, 656), radius=18, fill=cover)
    draw.rectangle((180, 64, 236, 656), fill=(31, 27, 22))
    draw.rectangle((300, 300, 700, 340), fill=band)
    image.save(path, 'JPEG', quality=86)


def _device_photo(path):
    image = Image.new('RGB', (960, 720), (250, 250, 250))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((300, 80, 660, 640), radius=28, fill=(48, 48, 46))
    draw.rounded_rectangle((332, 120, 628, 280), radius=8, fill=(226, 228, 220))
    for index in range(4):
        y = 340 + index * 64
        draw.rounded_rectangle((348, y, 444, y + 44), radius=6, fill=(90, 92, 88))
        draw.rounded_rectangle((468, y, 612, y + 44), radius=6, fill=(214, 243, 74) if index == 3 else (90, 92, 88))
    image.save(path, 'JPEG', quality=86)


def _stack_photo(path):
    image = Image.new('RGB', (960, 720), (250, 250, 250))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((200, 150, 760, 560), radius=8, fill=(232, 226, 214))
    draw.rounded_rectangle((220, 120, 780, 530), radius=8, fill=(244, 239, 230))
    draw.rounded_rectangle((240, 90, 800, 500), radius=8, fill=(251, 247, 239))
    draw.rectangle((300, 220, 680, 252), fill=(214, 243, 74))
    draw.rectangle((760, 70, 788, 180), fill=(61, 107, 15))
    image.save(path, 'JPEG', quality=86)
