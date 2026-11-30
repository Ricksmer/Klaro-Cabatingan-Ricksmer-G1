from django.urls import path

from . import views

app_name = 'politicians'

urlpatterns = [
    path('manage/', views.manage_list, name='manage'),
    path('manage/add/', views.politician_create, name='add'),
    path('manage/<int:pk>/edit/', views.politician_edit, name='edit'),
    path('manage/<int:pk>/delete/', views.politician_delete, name='delete'),
    path('manage/parties/', views.party_list, name='party_list'),
    path('manage/parties/add/', views.party_create, name='party_add'),
    path('manage/parties/<int:pk>/edit/', views.party_edit, name='party_edit'),
    path('manage/parties/<int:pk>/delete/', views.party_delete, name='party_delete'),
    path('', views.directory, name='directory'),
    path('<int:pk>/', views.detail, name='detail'),
]
