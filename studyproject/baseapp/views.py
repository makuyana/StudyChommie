from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import MyUserCreationForm, RoomForm, UserForm
from .models import AiClassroom, ClassSession, Message, Reaction, Room, Topic, User


def _safe_next(raw):
    if not raw or not raw.startswith('/') or raw.startswith('//'):
        return reverse('home')
    return raw


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        email = User.objects.normalize_email((request.POST.get('email') or '').strip()).lower()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            return redirect(_safe_next(request.POST.get('next')))
        messages.error(request, 'Email or password does not match')

    return render(
        request,
        'baseapp/login_register.html',
        {'page': 'login', 'next': request.GET.get('next', '')},
    )


def logoutUser(request):
    logout(request)
    return redirect('home')


def registerPage(request):
    if request.user.is_authenticated:
        return redirect('home')

    form = MyUserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save(commit=False)
        user.username = (user.username or '').lower()
        user.email = User.objects.normalize_email(user.email or '').lower()
        user.save()
        login(request, user)
        return redirect('home')
    elif request.method == 'POST':
        messages.error(request, 'Check the form and try again')

    return render(request, 'baseapp/login_register.html', {'form': form})


def home(request):
    q = (request.GET.get('q') or '').strip()
    rooms = (
        Room.objects.select_related('host', 'topic')
        .annotate(member_count=Count('participants', distinct=True))
    )
    if q:
        rooms = rooms.filter(
            Q(topic__name__icontains=q)
            | Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(school__icontains=q)
            | Q(module_code__icontains=q)
        )

    topics = Topic.objects.annotate(room_count=Count('room')).order_by('-room_count', 'name')
    activity = Message.objects.select_related('user', 'room')
    if q:
        activity = activity.filter(
            Q(room__topic__name__icontains=q) | Q(room__name__icontains=q) | Q(body__icontains=q)
        )

    demo_class = (
        ClassSession.objects.filter(kind=ClassSession.TUTOR)
        .select_related('room')
        .order_by('pk')
        .first()
    )
    ai_classrooms = (
        AiClassroom.objects.select_related('room')
        .annotate(lesson_count=Count('lessons', distinct=True), test_count=Count('tests', distinct=True))
        .order_by('module_code')[:4]
    )

    return render(
        request,
        'baseapp/home.html',
        {
            'rooms': rooms,
            'room_count': rooms.count(),
            'topics': topics[:8],
            'topic_total': topics.count(),
            'room_messages': activity[:8],
            'search_query': q,
            'demo_class': demo_class,
            'ai_classrooms': ai_classrooms,
        },
    )


def room(request, pk):
    room_obj = get_object_or_404(
        Room.objects.select_related('host', 'topic'),
        id=pk,
    )

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        body = (request.POST.get('body') or '').strip()
        if body:
            Message.objects.create(user=request.user, room=room_obj, body=body)
            room_obj.participants.add(request.user)
            room_obj.touch()
        return redirect('room', pk=room_obj.id)

    room_messages = (
        room_obj.message_set.select_related('user')
        .annotate(boost_count=Count('reactions'))
        .order_by('created')
    )
    boosted_ids = []
    if request.user.is_authenticated:
        boosted_ids = list(
            Reaction.objects.filter(user=request.user, message__room=room_obj).values_list(
                'message_id', flat=True
            )
        )

    return render(
        request,
        'baseapp/room.html',
        {
            'room': room_obj,
            'room_messages': room_messages,
            'participants': room_obj.participants.all().order_by('name', 'username'),
            'classes': room_obj.classes.select_related('host'),
            'shares': room_obj.shares.select_related('user'),
            'boosted_ids': boosted_ids,
            'joined': request.user.is_authenticated and room_obj.participants.filter(pk=request.user.pk).exists(),
        },
    )


@login_required
@require_POST
def join_room(request, pk):
    room_obj = get_object_or_404(Room, id=pk)
    room_obj.participants.add(request.user)
    room_obj.touch()
    return redirect('room', pk=room_obj.id)


@login_required
@require_POST
def react(request, pk):
    message = get_object_or_404(Message, id=pk)
    existing = Reaction.objects.filter(user=request.user, message=message)
    if existing.exists():
        existing.delete()
    else:
        Reaction.objects.create(user=request.user, message=message)
    return redirect('room', pk=message.room_id)


def userProfile(request, pk):
    profile = get_object_or_404(User, id=pk)
    hosted = (
        profile.room_set.select_related('host', 'topic')
        .annotate(member_count=Count('participants', distinct=True))
    )
    joined = (
        profile.participants.select_related('host', 'topic')
        .exclude(host=profile)
        .annotate(member_count=Count('participants', distinct=True))
    )
    return render(
        request,
        'baseapp/profile.html',
        {
            'profile': profile,
            'rooms': hosted,
            'joined': joined,
            'room_messages': profile.message_set.select_related('room')[:12],
        },
    )


@login_required
def createroom(request):
    topics = Topic.objects.order_by('name')
    form = RoomForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        topic, _created = Topic.objects.get_or_create(name=form.cleaned_data['topic'].strip())
        room_obj = Room.objects.create(
            host=request.user,
            topic=topic,
            name=form.cleaned_data['name'].strip(),
            description=form.cleaned_data['description'],
            school=form.cleaned_data['school'].strip(),
            module_code=form.cleaned_data['module_code'].strip(),
        )
        room_obj.participants.add(request.user)
        return redirect('room', pk=room_obj.id)
    return render(request, 'baseapp/room_form.html', {'form': form, 'topics': topics})


@login_required
def updateRoom(request, pk):
    room_obj = get_object_or_404(Room.objects.select_related('topic'), id=pk)
    if request.user != room_obj.host:
        return HttpResponseForbidden('Only the host can edit this room')

    topics = Topic.objects.order_by('name')
    initial = {
        'topic': room_obj.topic.name if room_obj.topic else '',
        'name': room_obj.name,
        'module_code': room_obj.module_code,
        'school': room_obj.school,
        'description': room_obj.description or '',
    }
    form = RoomForm(request.POST or None, initial=None if request.method == 'POST' else initial)
    if request.method == 'POST' and form.is_valid():
        topic, _created = Topic.objects.get_or_create(name=form.cleaned_data['topic'].strip())
        room_obj.topic = topic
        room_obj.name = form.cleaned_data['name'].strip()
        room_obj.module_code = form.cleaned_data['module_code'].strip()
        room_obj.school = form.cleaned_data['school'].strip()
        room_obj.description = form.cleaned_data['description']
        room_obj.save()
        return redirect('room', pk=room_obj.id)

    return render(
        request,
        'baseapp/room_form.html',
        {'form': form, 'topics': topics, 'room': room_obj},
    )


@login_required
def deleteRoom(request, pk):
    room_obj = get_object_or_404(Room, id=pk)
    if request.user != room_obj.host:
        return HttpResponseForbidden('Only the host can delete this room')
    if request.method == 'POST':
        room_obj.delete()
        return redirect('home')
    return render(
        request,
        'baseapp/delete.html',
        {'obj': room_obj, 'back': reverse('room', args=[room_obj.id])},
    )


@login_required
def deleteMessage(request, pk):
    message = get_object_or_404(Message, id=pk)
    if request.user != message.user:
        return HttpResponseForbidden('Only the author can delete this message')
    if request.method == 'POST':
        room_id = message.room_id
        message.delete()
        return redirect('room', pk=room_id)
    return render(
        request,
        'baseapp/delete.html',
        {'obj': message, 'back': reverse('room', args=[message.room_id])},
    )


@login_required
def updateUser(request):
    form = UserForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('user-profile', pk=request.user.id)
    return render(request, 'baseapp/update_user.html', {'form': form})


def topicsPage(request):
    q = (request.GET.get('q') or '').strip()
    topics = Topic.objects.annotate(room_count=Count('room')).order_by('name')
    if q:
        topics = topics.filter(name__icontains=q)
    return render(request, 'baseapp/topics.html', {'topics': topics, 'search_query': q})


def activityPage(request):
    room_messages = Message.objects.select_related('user', 'room')
    return render(request, 'baseapp/activity.html', {'room_messages': room_messages[:50]})
