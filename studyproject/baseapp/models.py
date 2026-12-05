from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from .managers import CustomUserManager


class User(AbstractUser):
    name = models.CharField(max_length=200, null=True)
    email = models.EmailField(unique=True, null=True)
    bio = models.TextField(null=True, blank=True)
    avatar = models.ImageField(null=True, blank=True, default='avatar.svg', upload_to='avatars/')
    school = models.CharField(max_length=200, blank=True, default='')
    course = models.CharField(max_length=200, blank=True, default='')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def display_name(self):
        return self.name or self.username or self.email


class Topic(models.Model):
    name = models.CharField(max_length=200)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Room(models.Model):
    host = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    topic = models.ForeignKey(Topic, on_delete=models.SET_NULL, null=True)
    name = models.CharField(max_length=200)
    description = models.TextField(null=True, blank=True)
    school = models.CharField(max_length=200, blank=True, default='')
    module_code = models.CharField(max_length=40, blank=True, default='')
    is_ai = models.BooleanField(default=False)
    participants = models.ManyToManyField(User, related_name='participants', blank=True)
    updated = models.DateTimeField(auto_now=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-updated', '-created']

    def __str__(self):
        return self.name

    def touch(self):
        self.save(update_fields=['updated'])


class Message(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    body = models.TextField()
    updated = models.DateTimeField(auto_now=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-updated', '-created']

    def __str__(self):
        return self.body[0:50]


class Reaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='reactions')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'message'], name='unique_message_boost'),
        ]

    def __str__(self):
        return f'boost {self.message_id}'


class ClassSession(models.Model):
    LINK = 'link'
    IN_ROOM = 'in_room'
    TUTOR = 'tutor'
    KIND_CHOICES = [
        (LINK, 'Meeting link'),
        (IN_ROOM, 'In this room'),
        (TUTOR, 'Tutor class'),
    ]

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='classes')
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='hosted_classes'
    )
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=IN_ROOM)
    meeting_link = models.URLField(blank=True, default='')
    content = models.TextField(blank=True, default='')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['starts_at']

    def __str__(self):
        return self.title

    @property
    def is_past(self):
        return self.starts_at < timezone.now()


class Share(models.Model):
    PAPER = 'paper'
    NOTES = 'notes'
    CODE = 'code'
    PROJECT = 'project'
    KIND_CHOICES = [
        (PAPER, 'Past paper'),
        (NOTES, 'Notes'),
        (CODE, 'Code'),
        (PROJECT, 'Project'),
    ]

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='shares')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='shares')
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    file = models.FileField(upload_to='shares/', blank=True)
    link = models.URLField(blank=True, default='')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return self.title


class TeammateCall(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='teammate_calls')
    title = models.CharField(max_length=200)
    course = models.CharField(max_length=200, blank=True, default='')
    school = models.CharField(max_length=200, blank=True, default='')
    detail = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return self.title


class Listing(models.Model):
    NEW = 'new'
    LIKE_NEW = 'like_new'
    GOOD = 'good'
    FAIR = 'fair'
    WORN = 'worn'
    CONDITION_CHOICES = [
        (NEW, 'New'),
        (LIKE_NEW, 'Like new'),
        (GOOD, 'Good'),
        (FAIR, 'Fair'),
        (WORN, 'Worn'),
    ]

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='listings')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
    )
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default=GOOD)
    contact = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return self.title


class ListingPhoto(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='listings/')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created']

    def __str__(self):
        return f'photo {self.listing_id}'


class TutorExchange(models.Model):
    DEMO = 'demo'
    LIVE = 'live'
    SOURCE_CHOICES = [
        (DEMO, 'Prepared example'),
        (LIVE, 'Tutor'),
    ]

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='tutor_exchanges')
    session = models.ForeignKey(
        ClassSession, on_delete=models.CASCADE, related_name='exchanges', null=True, blank=True
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='tutor_exchanges'
    )
    question = models.TextField()
    answer = models.TextField()
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default=DEMO)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created']

    def __str__(self):
        return self.question[:50]


class AiClassroom(models.Model):
    DEMO = 'demo'
    LIVE = 'live'
    SOURCE_CHOICES = [
        (DEMO, 'Prepared example'),
        (LIVE, 'Tutor'),
    ]

    room = models.OneToOneField(Room, on_delete=models.CASCADE, related_name='ai_classroom')
    module_code = models.CharField(max_length=40)
    module_name = models.CharField(max_length=200)
    school = models.CharField(max_length=200, blank=True, default='')
    syllabus = models.TextField(blank=True, default='')
    syllabus_file = models.FileField(upload_to='syllabi/', blank=True)
    exam_format = models.TextField()
    books = models.TextField(blank=True, default='')
    plan = models.TextField(blank=True, default='')
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default=DEMO)
    week_start = models.DateField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_classrooms',
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['module_code', 'module_name']

    def __str__(self):
        return f'{self.module_code} {self.module_name}'


class Lesson(models.Model):
    DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday')

    classroom = models.ForeignKey(AiClassroom, on_delete=models.CASCADE, related_name='lessons')
    day_index = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=200)
    explanation = models.TextField()
    examples = models.TextField()
    practice = models.TextField()

    class Meta:
        ordering = ['day_index']
        constraints = [
            models.UniqueConstraint(fields=['classroom', 'day_index'], name='unique_lesson_day'),
        ]

    def __str__(self):
        return self.title

    @property
    def day_name(self):
        if 0 <= self.day_index < len(self.DAYS):
            return self.DAYS[self.day_index]
        return 'Lesson'

    @property
    def on_date(self):
        return self.classroom.week_start + timedelta(days=self.day_index)


class LessonQuestion(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='questions')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='lesson_questions'
    )
    question = models.TextField()
    answer = models.TextField()
    source = models.CharField(max_length=10, default=TutorExchange.DEMO)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created']

    def __str__(self):
        return self.question[:50]


class LessonCompletion(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='completions')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='lesson_completions'
    )
    completed = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['lesson', 'user'], name='unique_lesson_completion'),
        ]


class ModuleTest(models.Model):
    classroom = models.ForeignKey(AiClassroom, on_delete=models.CASCADE, related_name='tests')
    number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=200)
    duration_minutes = models.PositiveIntegerField(default=120)
    instructions = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['number']
        constraints = [
            models.UniqueConstraint(fields=['classroom', 'number'], name='unique_module_test'),
        ]

    def __str__(self):
        return self.title

    @property
    def max_score(self):
        return sum(question.marks for question in self.questions.all())


class TestQuestion(models.Model):
    MCQ = 'mcq'
    SHORT = 'short'
    LONG = 'long'
    KIND_CHOICES = [
        (MCQ, 'Multiple choice'),
        (SHORT, 'Short answer'),
        (LONG, 'Long answer'),
    ]

    test = models.ForeignKey(ModuleTest, on_delete=models.CASCADE, related_name='questions')
    order = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    prompt = models.TextField()
    options = models.TextField(blank=True, default='')
    answer_key = models.TextField(blank=True, default='')
    marks = models.PositiveSmallIntegerField(default=1)
    rubric = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['order']

    def __str__(self):
        return self.prompt[:50]

    def choice_list(self):
        rows = []
        for line in (self.options or '').splitlines():
            cleaned = line.strip()
            if len(cleaned) >= 3 and cleaned[1] == '.':
                rows.append((cleaned[0], cleaned[3:].strip() if cleaned[2] == ' ' else cleaned[2:].strip()))
        return rows


class TestAttempt(models.Model):
    test = models.ForeignKey(ModuleTest, on_delete=models.CASCADE, related_name='attempts')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='test_attempts'
    )
    score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    max_score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    source = models.CharField(max_length=10, default=AiClassroom.DEMO)
    submitted = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted']

    def __str__(self):
        return f'{self.user_id} {self.score}'


class TestResponse(models.Model):
    attempt = models.ForeignKey(TestAttempt, on_delete=models.CASCADE, related_name='responses')
    question = models.ForeignKey(TestQuestion, on_delete=models.CASCADE)
    body = models.TextField(blank=True, default='')
    awarded = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    feedback = models.TextField(blank=True, default='')

    def __str__(self):
        return self.body[:50]
