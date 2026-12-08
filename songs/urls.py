from django.urls import path

from . import views

app_name = 'songs'

urlpatterns = [
    path('', views.song_list, name='list'),
    path('new/', views.song_create, name='create'),
    path('browse/', views.song_catalog, name='catalog'),
    path('browse/<slug:slug>/add/', views.catalog_add, name='catalog_add'),
    path('presets/', views.admin_preset_list, name='admin_presets'),
    path('presets/new/', views.admin_preset_create, name='admin_preset_create'),
    path('presets/<int:pk>/edit/', views.admin_preset_edit, name='admin_preset_edit'),
    path('diagrams/', views.diagram_list, name='diagrams'),
    path('diagrams/<int:pk>/delete/', views.diagram_delete, name='diagram_delete'),
    path('<int:pk>/', views.song_detail, name='detail'),
    path('<int:pk>/stage/', views.song_stage, name='stage'),
    path('<int:pk>/edit/', views.song_edit, name='edit'),
    path('<int:pk>/delete/', views.song_delete, name='delete'),
]
