from django.contrib import admin

from .models import (
    AiClassroom,
    ClassSession,
    Lesson,
    Listing,
    ListingPhoto,
    Message,
    ModuleTest,
    Reaction,
    Room,
    Share,
    TeammateCall,
    Topic,
    TutorExchange,
    User,
)

admin.site.register(User)
admin.site.register(Room)
admin.site.register(Topic)
admin.site.register(Message)
admin.site.register(Reaction)
admin.site.register(ClassSession)
admin.site.register(Share)
admin.site.register(TeammateCall)
admin.site.register(Listing)
admin.site.register(ListingPhoto)
admin.site.register(TutorExchange)
admin.site.register(AiClassroom)
admin.site.register(Lesson)
admin.site.register(ModuleTest)
