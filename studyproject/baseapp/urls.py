from django.urls import path

from . import community, tutor, views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logoutUser, name='logout'),
    path('register/', views.registerPage, name='register'),
    path('', views.home, name='home'),
    path('room/<str:pk>/', views.room, name='room'),
    path('room/<str:pk>/join/', views.join_room, name='join-room'),
    path('room/<str:pk>/class/new/', community.class_create, name='class-create'),
    path('room/<str:pk>/share/new/', community.share_create, name='share-create'),
    path('room/<str:pk>/tutor/<int:class_id>/', tutor.tutor_class, name='tutor-class'),
    path('profile/<str:pk>/', views.userProfile, name='user-profile'),
    path('create-room/', views.createroom, name='create-room'),
    path('update-room/<str:pk>/', views.updateRoom, name='update-room'),
    path('delete-room/<str:pk>/', views.deleteRoom, name='delete-room'),
    path('delete-message/<str:pk>/', views.deleteMessage, name='delete-message'),
    path('boost/<str:pk>/', views.react, name='react'),
    path('update-user/', views.updateUser, name='update-user'),
    path('topics/', views.topicsPage, name='topics'),
    path('activity/', views.activityPage, name='activity'),
    path('teammates/', community.teammates, name='teammates'),
    path('teammates/new/', community.teammate_create, name='teammate-create'),
    path('teammates/<int:pk>/delete/', community.teammate_delete, name='teammate-delete'),
    path('market/', community.market, name='market'),
    path('market/new/', community.listing_create, name='listing-create'),
    path('market/<int:pk>/', community.listing_detail, name='listing'),
    path('market/<int:pk>/edit/', community.listing_edit, name='listing-edit'),
    path('market/<int:pk>/delete/', community.listing_delete, name='listing-delete'),
]
