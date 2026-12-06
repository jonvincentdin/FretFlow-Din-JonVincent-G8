from django.urls import path

from . import views

app_name = 'setlists'

urlpatterns = [
    path('', views.setlist_list, name='list'),
    path('new/', views.setlist_create, name='create'),
    path('<int:pk>/', views.setlist_detail, name='detail'),
    path('<int:pk>/edit/', views.setlist_edit, name='edit'),
    path('<int:pk>/delete/', views.setlist_delete, name='delete'),
    path('<int:pk>/add/', views.add_song, name='add'),
    path('<int:pk>/entries/<int:entry_pk>/edit/', views.entry_edit, name='entry_edit'),
    path('<int:pk>/entries/<int:entry_pk>/remove/', views.entry_remove, name='entry_remove'),
    path('<int:pk>/entries/<int:entry_pk>/move/', views.entry_move, name='entry_move'),
    path('<int:pk>/stage/start/', views.stage_start, name='stage_start'),
    path('<int:pk>/stage/', views.stage, name='stage'),
    path('<int:pk>/stage/navigate/', views.stage_navigate, name='stage_navigate'),
    path('<int:pk>/stage/end/', views.stage_end, name='stage_end'),
]
