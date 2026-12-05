from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .classroom_ai import generate_plan, mark_question, open_classroom, read_upload
from .forms import ClassroomForm
from .models import (
    AiClassroom,
    Lesson,
    LessonCompletion,
    LessonQuestion,
    ModuleTest,
    TestAttempt,
    TestResponse,
    User,
)
from .tutor import answer_question


def _rows(classroom):
    totals = {}
    people = {}
    attempts = (
        TestAttempt.objects.filter(test__classroom=classroom)
        .select_related('user', 'test')
    )
    for attempt in attempts:
        people[attempt.user_id] = attempt.user
        slot = totals.setdefault(attempt.user_id, {})
        previous = slot.get(attempt.test_id)
        if previous is None or attempt.score > previous:
            slot[attempt.test_id] = attempt.score
    done = {
        row['user_id']: row['n']
        for row in LessonCompletion.objects.filter(lesson__classroom=classroom)
        .values('user_id')
        .annotate(n=Count('id'))
    }
    for user_id, count in done.items():
        totals.setdefault(user_id, {})
        if user_id not in people:
            people[user_id] = User.objects.filter(pk=user_id).first()
    test_ids = list(classroom.tests.order_by('number').values_list('id', flat=True))
    rows = []
    for user_id, scores in totals.items():
        user = people.get(user_id)
        if user is None:
            continue
        total = sum((scores.get(test_id) or Decimal(0)) for test_id in test_ids)
        rows.append(
            {
                'user': user,
                'score': total,
                'lessons': done.get(user_id, 0),
                'tests': [scores.get(test_id) for test_id in test_ids],
            }
        )
    rows.sort(key=lambda row: (-row['score'], -row['lessons'], (row['user'].name or row['user'].username or '').lower()))
    for index, row in enumerate(rows, start=1):
        row['rank'] = index
        row['top'] = index <= 3
        row['lead'] = index == 1
    return rows


def ai_classes(request):
    classrooms = (
        AiClassroom.objects.select_related('room')
        .annotate(lesson_count=Count('lessons', distinct=True), test_count=Count('tests', distinct=True))
        .order_by('module_code')
    )
    return render(request, 'baseapp/ai_classes.html', {'classrooms': classrooms})


@login_required
def ai_create(request):
    form = ClassroomForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        uploaded = read_upload(data.get('syllabus_file'))
        syllabus = (data.get('syllabus') or '').strip()
        if uploaded:
            syllabus = f'{syllabus}\n\n{uploaded}'.strip()
        spec = {
            'module_code': data['module_code'].strip(),
            'module_name': data['module_name'].strip(),
            'school': (data.get('school') or '').strip(),
            'syllabus': syllabus,
            'exam_format': data['exam_format'].strip(),
            'books': data['books'].strip(),
        }
        generated, source = generate_plan(spec)
        classroom = open_classroom(
            request.user,
            spec,
            generated,
            source,
            syllabus_file=data.get('syllabus_file'),
        )
        return redirect('ai-classroom', pk=classroom.id)
    return render(request, 'baseapp/ai_form.html', {'form': form})


def ai_classroom(request, pk):
    classroom = get_object_or_404(
        AiClassroom.objects.select_related('room', 'room__host'),
        id=pk,
    )
    done_ids = []
    if request.user.is_authenticated:
        done_ids = list(
            LessonCompletion.objects.filter(
                user=request.user, lesson__classroom=classroom
            ).values_list('lesson_id', flat=True)
        )
    return render(
        request,
        'baseapp/ai_classroom.html',
        {
            'classroom': classroom,
            'lessons': classroom.lessons.all(),
            'tests': classroom.tests.all(),
            'done_ids': done_ids,
            'lesson_total': classroom.lessons.count(),
        },
    )


def ai_lesson(request, pk, lesson_id):
    classroom = get_object_or_404(AiClassroom.objects.select_related('room'), id=pk)
    lesson = get_object_or_404(Lesson, id=lesson_id, classroom=classroom)
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        action = request.POST.get('action')
        if action == 'done':
            LessonCompletion.objects.get_or_create(lesson=lesson, user=request.user)
        else:
            question = (request.POST.get('question') or '').strip()
            if question:
                label = f'{classroom.module_code} {classroom.module_name}, {lesson.title}'
                answer, source = answer_question(question, label)
                LessonQuestion.objects.create(
                    lesson=lesson,
                    user=request.user,
                    question=question[:4000],
                    answer=answer,
                    source=source,
                )
                classroom.room.participants.add(request.user)
        return redirect('ai-lesson', pk=classroom.id, lesson_id=lesson.id)
    completed = False
    if request.user.is_authenticated:
        completed = LessonCompletion.objects.filter(lesson=lesson, user=request.user).exists()
    return render(
        request,
        'baseapp/ai_lesson.html',
        {
            'classroom': classroom,
            'lesson': lesson,
            'questions': lesson.questions.select_related('user'),
            'completed': completed,
        },
    )


def ai_test(request, pk, number):
    classroom = get_object_or_404(AiClassroom, id=pk)
    test = get_object_or_404(ModuleTest, classroom=classroom, number=number)
    questions = list(test.questions.all())
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        marked = []
        sources = []
        total = Decimal(0)
        maximum = Decimal(0)
        for question in questions:
            awarded, feedback, source = mark_question(question, request.POST.get(f'q-{question.id}', ''))
            marked.append((question, request.POST.get(f'q-{question.id}', ''), awarded, feedback))
            sources.append(source)
            total += awarded
            maximum += Decimal(question.marks)
        source = AiClassroom.DEMO if AiClassroom.DEMO in sources else AiClassroom.LIVE
        attempt = TestAttempt.objects.create(
            test=test,
            user=request.user,
            score=total,
            max_score=maximum,
            source=source,
        )
        TestResponse.objects.bulk_create(
            [
                TestResponse(
                    attempt=attempt,
                    question=question,
                    body=(body or '')[:8000],
                    awarded=awarded,
                    feedback=feedback,
                )
                for question, body, awarded, feedback in marked
            ]
        )
        classroom.room.participants.add(request.user)
        return redirect('ai-result', pk=classroom.id, number=test.number, attempt_id=attempt.id)
    best = None
    if request.user.is_authenticated:
        best = (
            TestAttempt.objects.filter(test=test, user=request.user).order_by('-score').first()
        )
    return render(
        request,
        'baseapp/ai_test.html',
        {'classroom': classroom, 'test': test, 'questions': questions, 'best': best},
    )


@login_required
def ai_result(request, pk, number, attempt_id):
    classroom = get_object_or_404(AiClassroom, id=pk)
    test = get_object_or_404(ModuleTest, classroom=classroom, number=number)
    attempt = get_object_or_404(
        TestAttempt.objects.select_related('user'),
        id=attempt_id,
        test=test,
        user=request.user,
    )
    responses = attempt.responses.select_related('question')
    return render(
        request,
        'baseapp/ai_result.html',
        {'classroom': classroom, 'test': test, 'attempt': attempt, 'responses': responses},
    )


def ai_board(request, pk):
    classroom = get_object_or_404(
        AiClassroom.objects.select_related('room'),
        id=pk,
    )
    return render(
        request,
        'baseapp/ai_board.html',
        {
            'classroom': classroom,
            'rows': _rows(classroom),
            'tests': classroom.tests.order_by('number'),
        },
    )
