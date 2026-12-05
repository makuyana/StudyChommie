import json
import os
import urllib.error
import urllib.request
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import (
    AiClassroom,
    Lesson,
    ModuleTest,
    Room,
    TestQuestion,
    Topic,
    User,
)
DEMO_COURSE = 'Demo course. No API key is set, so this week is a prepared example.'
FALLBACK_COURSE = 'Demo course. The tutor service did not respond, so this week is a prepared example.'

COS_SYLLABUS = (
    'Unit 1. Variables, types and assignment.\n'
    'Unit 2. Conditions with if, elif and else.\n'
    'Unit 3. Loops and a running total.\n'
    'Unit 4. Functions, parameters and return.\n'
    'Unit 5. Lists, indexing and a short program.'
)
COS_EXAM = (
    'Two hours. Section A is multiple choice, about a fifth of the marks. '
    'Section B is short code traces. Section C is one longer program.'
)
COS_BOOKS = 'Think Python, chapters 2 to 5. COS1511 study guide, units 1 to 3.'


def teaching_week_start(day=None):
    day = day or timezone.localdate()
    monday = day - timedelta(days=day.weekday())
    if day.weekday() >= 5:
        monday = monday + timedelta(days=7)
    return monday


def tutor_user():
    user, created = User.objects.get_or_create(
        email='tutor@studychommie.test',
        defaults={
            'username': 'studychommie-tutor',
            'name': 'StudyChommie tutor',
            'bio': 'Hosts module classrooms. Lessons run Monday to Friday, then two tests.',
        },
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=['password'])
    return user


def _norm(value):
    return ' '.join((value or '').lower().split())


def _chat(system, user_text):
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    model = os.environ.get('OPENAI_MODEL', 'gpt-4o-mini').strip() or 'gpt-4o-mini'
    payload = {
        'model': model,
        'temperature': 0.3,
        'messages': [
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': user_text[:12000]},
        ],
    }
    request = urllib.request.Request(
        'https://api.openai.com/v1/chat/completions',
        data=json.dumps(payload).encode(),
        headers={
            'Authorization': f'Bearer {key}',
            'Content-Type': 'application/json',
        },
        method='POST',
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        data = json.loads(response.read().decode())
    return data['choices'][0]['message']['content'].strip()


def _strip_fences(text):
    cleaned = text.strip()
    if cleaned.startswith('```'):
        cleaned = cleaned.split('\n', 1)[-1]
        if cleaned.endswith('```'):
            cleaned = cleaned[: cleaned.rfind('```')]
    return cleaned.strip()


def _programming_pack(spec):
    code = spec['module_code']
    name = spec['module_name']
    lessons = [
        {
            'title': 'Variables and assignment',
            'explanation': (
                f'{code} starts with names and values. A variable is a name tied to a value. '
                'count = 0 creates count. A later line can read count or assign a new value. '
                'Use a name that says what it holds, such as total or student_count.'
            ),
            'examples': (
                'count = 0\n'
                'count = count + 1\n'
                'name = "Thandi"\n\n'
                'After these lines count is 1 and name is Thandi. '
                'A single = assigns. == compares two values and is not an assignment.'
            ),
            'practice': 'On paper, start total at 10, add 4, then subtract 2. Write the value after each line.',
        },
        {
            'title': 'Conditions',
            'explanation': (
                'An if statement runs its indented block only when the condition is true. '
                'elif covers the next case. else covers everything that remains. '
                'In the exam, a condition question usually asks which branch runs for one input.'
            ),
            'examples': (
                'mark = 48\n'
                'if mark >= 50:\n'
                '    print("pass")\n'
                'else:\n'
                '    print("retry")\n\n'
                'mark is 48, so the else branch runs and the program prints retry.'
            ),
            'practice': 'Trace the same program with mark = 50 and with mark = 49. Write both prints.',
        },
        {
            'title': 'Loops and a running total',
            'explanation': (
                'A for loop walks a sequence. range(4) gives 0, 1, 2 and 3. '
                'A total created before the loop keeps its value from one turn to the next. '
                'Section B of the exam often asks you to write the printed numbers in order.'
            ),
            'examples': (
                'total = 0\n'
                'for i in range(4):\n'
                '    total = total + i\n'
                '    print(total)\n\n'
                'The prints are 0, then 1, then 3, then 6.'
            ),
            'practice': 'Change the loop to range(3) and write the three printed numbers.',
        },
        {
            'title': 'Functions',
            'explanation': (
                'A function is a named block you can call. The names in the definition are parameters. '
                'The values you pass are arguments. return sends a value back. '
                'With no return, the caller gets None. Section C often asks for one function.'
            ),
            'examples': (
                'def greet(name):\n'
                '    return "Hello " + name\n\n'
                'print(greet("Thandi"))\n\n'
                'This prints Hello Thandi. greet("Thandi") is the call. The return value is the text.'
            ),
            'practice': 'Write double(n) so it returns n + n. Then write what double(6) gives back.',
        },
        {
            'title': 'Lists and a short program',
            'explanation': (
                f'The last {name} lesson puts the week into one program. '
                'A list keeps values in order. The first item is marks[0]. len(marks) counts the items. '
                'A loop can visit each item without an index.'
            ),
            'examples': (
                'marks = [68, 74, 81]\n'
                'total = 0\n'
                'for mark in marks:\n'
                '    total = total + mark\n'
                'print(total)\n\n'
                'The program prints 223. marks[0] is 68.'
            ),
            'practice': 'Add a function average(marks) that returns the total divided by the length. Try it on [68, 74, 81].',
        },
    ]
    tests = [
        _exam(
            1,
            'Test 1, shortened paper',
            [
                _mcq('What does range(3) give?', ['1, 2, 3', '0, 1, 2', '0, 1, 2, 3'], 'B', 2),
                _mcq('Which symbol assigns a value to a name?', ['==', '='], 'B', 2),
                _mcq('A function sends a value back with', ['print', 'return'], 'B', 2),
                _mcq('marks[0] on a list is', ['the first item', 'the last item'], 'A', 2),
                _short(
                    'This program prints three numbers. Write them in order, separated by commas.\n\n'
                    'total = 0\nfor i in range(3):\n    total = total + i\n    print(total)',
                    '0, 1, 3',
                    4,
                ),
                _short('What does a function give back when it has no return line?', 'None', 4),
                _long(
                    'Write a function running_total(values) that starts at 0, adds each value, '
                    'prints the total on every step, and returns the final total.',
                    'Name the function running_total. Start total at 0. Loop over values. '
                    'Add, print, then return the total. Award full marks for a working function, '
                    'half for the right idea with a missing print or return.',
                    10,
                ),
            ],
        ),
        _exam(
            2,
            'Test 2, shortened paper',
            [
                _mcq('After count = 2 and count = count + 3, count is', ['2', '3', '5'], 'C', 2),
                _mcq('if mark >= 50 runs the pass branch when mark is', ['49', '50', '0'], 'B', 2),
                _mcq('len([4, 5, 6]) is', ['2', '3', '4'], 'B', 2),
                _mcq('== is used to', ['assign a name', 'compare two values'], 'B', 2),
                _short(
                    'What does this print?\n\nmark = 40\nif mark >= 50:\n    print("pass")\nelse:\n    print("retry")',
                    'retry',
                    4,
                ),
                _short('What is the first item of marks = [70, 80]?', '70', 4),
                _long(
                    'Write a function passed(marks) that returns how many items are 50 or more.',
                    'Loop over marks. Count items that are >= 50. Return the count. '
                    'Full marks for a correct count and return. Half for a loop that forgets to return.',
                    10,
                ),
            ],
        ),
    ]
    plan = (
        f'{DEMO_COURSE}\n\n'
        f'{code} {name} runs Monday to Friday, then two shortened papers in the section style of the exam: '
        'multiple choice, a short trace, and one longer function. '
        f'Bring {spec.get("books") or COS_BOOKS}.'
    )
    return {'plan': plan, 'lessons': lessons, 'tests': tests}


def _generic_pack(spec):
    code = spec['module_code']
    name = spec['module_name']
    syllabus = spec.get('syllabus') or f'{name} as described by the student.'
    exam = spec.get('exam_format') or 'A mixed paper of short questions and one longer answer.'
    books = spec.get('books') or 'The recommended book for this module.'
    pieces = [part.strip() for part in syllabus.split('\n') if part.strip()] or [syllabus]
    while len(pieces) < 5:
        pieces.append(pieces[-1])
    titles = [
        'What the module is asking',
        'The first core idea',
        'A worked case',
        'Practice under exam conditions',
        'Review before the tests',
    ]
    lessons = []
    for index, title in enumerate(titles):
        piece = pieces[index]
        lessons.append(
            {
                'title': title,
                'explanation': (
                    f'{code} {name}. {piece} '
                    'Read it once for the idea, then again for the words the exam is likely to use.'
                ),
                'examples': (
                    f'Worked from the exam format:\n{exam}\n\n'
                    f'Take this line of the syllabus and answer it in the form the paper uses:\n{piece}'
                ),
                'practice': f'Write a five-line answer to: {piece[:180]}',
            }
        )
    tests = [
        _exam(
            1,
            'Test 1, shortened paper',
            [
                _mcq(f'Which name is this classroom for?', [name, 'A different module'], 'A', 2),
                _mcq('A short question on this paper should be answered', ['in one or two lines', 'with a poster'], 'A', 2),
                _short(f'Write the module code.', code, 4),
                _long(
                    f'Using the syllabus, explain one idea from {name} in a short paragraph.',
                    'Names the idea, explains it in plain sentences, and stays on the syllabus. '
                    'Full marks for a specific explanation. Half for a vague restatement of the title.',
                    10,
                ),
            ],
        ),
        _exam(
            2,
            'Test 2, shortened paper',
            [
                _mcq('The longer question is marked with', ['a rubric', 'a coin toss'], 'A', 2),
                _short('Name one book or chapter you were told to use.', _first_line(books), 4),
                _long(
                    f'Answer one exam-style question on {name}. Use the section style in the exam notes.',
                    'Follows the exam format, uses a concrete point from the syllabus, and is long enough to mark. '
                    'Half marks for a relevant point with no structure.',
                    10,
                ),
            ],
        ),
    ]
    plan = (
        f'{DEMO_COURSE}\n\n'
        f'{code} {name} is a five-day week built from the syllabus you pasted, then two shortened tests '
        f'in this exam shape: {exam}'
    )
    return {'plan': plan, 'lessons': lessons, 'tests': tests}


def _first_line(text):
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:80]
    return text.strip()[:80]


def _mcq(prompt, choices, key, marks):
    letters = 'ABCDE'
    lines = [f'{letters[i]}. {choice}' for i, choice in enumerate(choices)]
    return {
        'kind': TestQuestion.MCQ,
        'prompt': prompt,
        'options': '\n'.join(lines),
        'answer_key': key,
        'marks': marks,
        'rubric': '',
    }


def _short(prompt, key, marks):
    return {
        'kind': TestQuestion.SHORT,
        'prompt': prompt,
        'options': '',
        'answer_key': key,
        'marks': marks,
        'rubric': '',
    }


def _long(prompt, rubric, marks):
    return {
        'kind': TestQuestion.LONG,
        'prompt': prompt,
        'options': '',
        'answer_key': '',
        'marks': marks,
        'rubric': rubric,
    }


def _exam(number, title, questions):
    return {
        'number': number,
        'title': title,
        'duration_minutes': 90,
        'instructions': (
            'Shortened paper in the style of the module exam. '
            'Multiple choice, short answers, then one longer answer. '
            'Demo questions, not a past paper.'
        ),
        'questions': questions,
    }


def looks_like_programming(spec):
    blob = ' '.join(
        [
            spec.get('module_code', ''),
            spec.get('module_name', ''),
            spec.get('syllabus', ''),
        ]
    ).lower()
    return any(word in blob for word in ('cos1511', 'programming', 'python'))


def demo_plan(spec, failed=False):
    pack = _programming_pack(spec) if looks_like_programming(spec) else _generic_pack(spec)
    if failed:
        pack = dict(pack)
        pack['plan'] = pack['plan'].replace(DEMO_COURSE, FALLBACK_COURSE, 1)
    return pack


def generate_plan(spec):
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    if not key:
        return demo_plan(spec), AiClassroom.DEMO
    system = (
        'You plan a one-week university module for South African students. '
        'Reply with JSON only, no markdown. Shape: '
        '{"plan": str, "lessons": [{"title", "explanation", "examples", "practice"}], '
        '"tests": [{"number", "title", "duration_minutes", "instructions", '
        '"questions": [{"kind": "mcq"|"short"|"long", "prompt", "options", "answer_key", "marks", "rubric"}]}]}. '
        'Exactly 5 lessons, Monday to Friday in order. Exactly 2 tests. '
        'Each test has at least 2 mcq, 1 short and 1 long question. '
        'mcq options is a string of lines like "A. text". answer_key for mcq is the letter. '
        'Long questions have an empty answer_key and a rubric. Keep each explanation under 120 words.'
    )
    user = (
        f"Module {spec['module_code']} {spec['module_name']} at {spec.get('school') or 'the student school'}.\n"
        f"Syllabus:\n{spec.get('syllabus', '')[:6000]}\n\n"
        f"Exam format:\n{spec.get('exam_format', '')[:2000]}\n\n"
        f"Books:\n{spec.get('books', '')[:2000]}"
    )
    try:
        raw = _strip_fences(_chat(system, user))
        data = json.loads(raw)
        if len(data.get('lessons') or []) < 5 or len(data.get('tests') or []) < 2:
            raise ValueError('incomplete plan')
        return data, AiClassroom.LIVE
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError, TimeoutError, TypeError):
        return demo_plan(spec, failed=True), AiClassroom.DEMO


def mark_question(question, body):
    text = (body or '').strip()
    if question.kind == TestQuestion.MCQ:
        picked = text[:1].upper()
        key = (question.answer_key or '').strip()[:1].upper()
        ok = bool(picked) and picked == key
        feedback = 'Correct' if ok else f'The key is {key}'
        awarded = question.marks if ok else 0
        return Decimal(awarded), feedback, 'auto'
    if question.kind == TestQuestion.SHORT:
        ok = _norm(text) == _norm(question.answer_key)
        feedback = 'Correct' if ok else f'The expected answer is {question.answer_key}'
        awarded = question.marks if ok else 0
        return Decimal(awarded), feedback, 'auto'
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    if key:
        try:
            raw = _chat(
                'You mark one long student answer. Reply with JSON only: {"score": number, "feedback": string}. '
                f'The score must be from 0 to {question.marks}.',
                f'Question:\n{question.prompt}\n\nRubric:\n{question.rubric}\n\nAnswer:\n{text[:4000]}',
            )
            data = json.loads(_strip_fences(raw))
            score = Decimal(str(data['score']))
            if score < 0:
                score = Decimal(0)
            if score > question.marks:
                score = Decimal(question.marks)
            feedback = str(data.get('feedback') or '').strip() or 'Marked from the rubric.'
            return score, feedback, AiClassroom.LIVE
        except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError, TimeoutError, TypeError):
            pass
    half = Decimal(question.marks) / Decimal(2)
    note = 'Demo mark. No API key is set, so this long answer received a prepared score.'
    if key:
        note = 'Demo mark. The tutor service did not respond, so this long answer received a prepared score.'
    return half, note, AiClassroom.DEMO


@transaction.atomic
def open_classroom(user, spec, generated, source, syllabus_file=None):
    host = tutor_user()
    topic, _created = Topic.objects.get_or_create(name=spec['module_name'].strip() or 'Module')
    room = Room.objects.create(
        host=host,
        topic=topic,
        name=f"{spec['module_code']} {spec['module_name']}".strip(),
        description=generated.get('plan') or '',
        school=spec.get('school') or '',
        module_code=spec['module_code'],
        is_ai=True,
    )
    room.participants.add(user, host)
    classroom = AiClassroom(
        room=room,
        module_code=spec['module_code'],
        module_name=spec['module_name'],
        school=spec.get('school') or '',
        syllabus=spec.get('syllabus') or '',
        exam_format=spec.get('exam_format') or '',
        books=spec.get('books') or '',
        plan=generated.get('plan') or '',
        source=source,
        week_start=teaching_week_start(),
        created_by=user,
    )
    if syllabus_file is not None:
        classroom.syllabus_file = syllabus_file
    classroom.save()
    for index, lesson in enumerate((generated.get('lessons') or [])[:5]):
        Lesson.objects.create(
            classroom=classroom,
            day_index=index,
            title=(lesson.get('title') or f'Lesson {index + 1}')[:200],
            explanation=lesson.get('explanation') or '',
            examples=lesson.get('examples') or '',
            practice=lesson.get('practice') or '',
        )
    for index, test_data in enumerate((generated.get('tests') or [])[:2], start=1):
        test = ModuleTest.objects.create(
            classroom=classroom,
            number=index,
            title=(test_data.get('title') or 'Test')[:200],
            duration_minutes=int(test_data.get('duration_minutes') or 90),
            instructions=test_data.get('instructions') or '',
        )
        for order, question in enumerate(test_data.get('questions') or [], start=1):
            kind = question.get('kind') or TestQuestion.SHORT
            if kind not in (TestQuestion.MCQ, TestQuestion.SHORT, TestQuestion.LONG):
                kind = TestQuestion.SHORT
            TestQuestion.objects.create(
                test=test,
                order=order,
                kind=kind,
                prompt=question.get('prompt') or 'Question',
                options=question.get('options') or '',
                answer_key=question.get('answer_key') or '',
                marks=int(question.get('marks') or 1),
                rubric=question.get('rubric') or '',
            )
    return classroom


def read_upload(upload):
    if upload is None:
        return ''
    raw = upload.read()
    try:
        upload.seek(0)
    except Exception:
        pass
    text = raw.decode('utf-8', errors='ignore')
    printable = sum(1 for char in text if char.isprintable() or char in '\n\r\t')
    if text.strip() and printable / max(len(text), 1) > 0.9:
        return text.strip()[:20000]
    return ''
