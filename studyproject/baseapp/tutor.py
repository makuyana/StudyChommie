import json
import os
import urllib.error
import urllib.request

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .models import ClassSession, TutorExchange

DEMO_NOTE = 'Demo answer. No API key is set, so this reply is a prepared example.'
FALLBACK_NOTE = 'Demo answer. The tutor service did not respond, so this reply is a prepared example.'

_SNIPPETS = (
    (
        ('for loop', 'while loop', 'loop'),
        'A for loop walks a sequence and keeps variables from the previous turn.\n\n'
        'total = 0\n'
        'for i in range(4):\n'
        '    total = total + i\n'
        '    print(total)\n\n'
        'range(4) gives 0, 1, 2 and 3. total is still there on the next turn, and i changes. '
        'The prints are 0, then 1, then 3, then 6.',
    ),
    (
        ('function', 'def '),
        'A function is a named block you can run more than once.\n\n'
        'def greet(name):\n'
        '    return "Hello " + name\n\n'
        'greet("Thandi") sends back Hello Thandi. The name in the parentheses is a parameter. '
        'return hands a value back to the line that called the function. With no return, you get None.',
    ),
    (
        ('variable', 'assign'),
        'A variable is a name tied to a value. count = 0 creates count. Later lines can read it '
        'or assign a new value. Pick a name that says what it holds, such as total or student_count, '
        'and keep the kind of value steady in a short program.',
    ),
    (
        ('list', 'array', 'index'),
        'A list keeps values in order.\n\n'
        'marks = [68, 74, 81]\n\n'
        'The first item is marks[0]. len(marks) is 3. A loop can visit each one: '
        'for mark in marks: print(mark).',
    ),
    (
        ('if ', 'condition', 'else'),
        'An if statement runs its indented block only when the condition is true.\n\n'
        'if mark >= 50:\n'
        '    print("pass")\n'
        'else:\n'
        '    print("retry")\n\n'
        'Use == when you compare two values. A single = assigns a variable instead.',
    ),
    (
        ('string', 'text', 'f-string'),
        'A string is text in quotes. first = "Thandi". You can join strings with +, or write '
        'an f-string: f"Hello {first}". len(first) counts the characters.',
    ),
)

_DEFAULT = (
    'Name the piece the question is about, then try a tiny example on paper. In this module that '
    'is usually a variable, a condition or a loop. Write it in Python, walk each line, and note '
    'what every variable holds before you go on.'
)


def canned_answer(question, failed=False):
    text = question.lower()
    body = _DEFAULT
    for keys, snippet in _SNIPPETS:
        if any(key in text for key in keys):
            body = snippet
            break
    note = FALLBACK_NOTE if failed else DEMO_NOTE
    return f'{note}\n\n{body}'


def answer_question(question, module_name):
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    if not key:
        return canned_answer(question), TutorExchange.DEMO

    model = os.environ.get('OPENAI_MODEL', 'gpt-4o-mini').strip() or 'gpt-4o-mini'
    payload = {
        'model': model,
        'temperature': 0.4,
        'messages': [
            {
                'role': 'system',
                'content': (
                    f'You tutor South African first-year students in {module_name}. '
                    'Answer in plain sentences, with one short example when it helps. '
                    'Stay under 180 words. If you are unsure, say so.'
                ),
            },
            {'role': 'user', 'content': question[:4000]},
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
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode())
        text = data['choices'][0]['message']['content'].strip()
        if not text:
            raise ValueError('empty tutor reply')
        return text, TutorExchange.LIVE
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError, TimeoutError):
        return canned_answer(question, failed=True), TutorExchange.DEMO


def module_label(room):
    parts = [room.module_code, room.topic.name if room.topic else '', room.name]
    label = ' '.join(part for part in parts if part).strip()
    return label or 'this module'


def tutor_class(request, pk, class_id):
    from .models import Room

    room = get_object_or_404(Room.objects.select_related('topic', 'host'), id=pk)
    session = get_object_or_404(ClassSession, id=class_id, room=room)
    if session.kind != ClassSession.TUTOR:
        return redirect('room', pk=room.id)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        question = (request.POST.get('question') or '').strip()
        if not question:
            messages.error(request, 'Write a question')
        else:
            answer, source = answer_question(question, module_label(room))
            TutorExchange.objects.create(
                room=room,
                session=session,
                user=request.user,
                question=question[:4000],
                answer=answer,
                source=source,
            )
            room.participants.add(request.user)
            room.touch()
        return redirect('tutor-class', pk=room.id, class_id=session.id)

    exchanges = session.exchanges.select_related('user')
    return render(
        request,
        'baseapp/tutor.html',
        {
            'room': room,
            'session': session,
            'exchanges': exchanges,
            'tutor_live': bool(os.environ.get('OPENAI_API_KEY', '').strip()),
        },
    )
