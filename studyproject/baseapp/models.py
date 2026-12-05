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
