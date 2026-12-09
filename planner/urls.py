
from django.urls import path
from . import views

urlpatterns = [
    path('health/', views.health_check, name='health_check'),
    path('users/', views.user_collection, name='user_collection'),
    path('users/<str:user_id>/', views.user_detail, name='user_detail'),
    path('users/<str:user_id>/teams/', views.get_user_teams, name='get_user_teams'),
    path('teams/', views.team_collection, name='team_collection'),
    path('teams/<str:team_id>/', views.team_detail, name='team_detail'),
    path('teams/<str:team_id>/users/', views.team_users, name='team_users'),
    path('teams/<str:team_id>/boards/', views.team_boards, name='team_boards'),
    path('boards/', views.board_collection, name='board_collection'),
    path('boards/<str:board_id>/close/', views.board_close, name='board_close'),
    path('boards/<str:board_id>/export/', views.board_export, name='board_export'),
    path('tasks/', views.task_collection, name='task_collection'),
    path('tasks/<str:task_id>/status/', views.task_status, name='task_status'),
]
