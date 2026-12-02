from django.urls import path

from . import views

app_name = 'civic'

urlpatterns = [
    # Sources (F-05)
    path('sources/', views.source_list, name='source_list'),
    path('sources/add/', views.source_create, name='source_add'),
    path('sources/<int:pk>/edit/', views.source_edit, name='source_edit'),
    path('sources/<int:pk>/delete/', views.source_delete, name='source_delete'),
    # News Entries (F-03, F-06)
    path('news/', views.article_list, name='article_list'),
    path('news/manage/', views.article_manage, name='article_manage'),
    path('news/manage/add/', views.article_create, name='article_add'),
    path('news/manage/<int:pk>/edit/', views.article_edit, name='article_edit'),
    path('news/manage/<int:pk>/delete/', views.article_delete, name='article_delete'),
    path('news/<int:pk>/', views.article_detail, name='article_detail'),
    # Civic Dictionary (F-04, F-06)
    path('dictionary/', views.dictionary_list, name='dictionary_list'),
    path('dictionary/manage/', views.dictionary_manage, name='dictionary_manage'),
    path('dictionary/manage/add/', views.dictionary_create, name='dictionary_add'),
    path('dictionary/manage/<int:pk>/edit/', views.dictionary_edit, name='dictionary_edit'),
    path('dictionary/manage/<int:pk>/delete/', views.dictionary_delete, name='dictionary_delete'),
    path('dictionary/<int:pk>/', views.dictionary_detail, name='dictionary_detail'),
    # Claim Comparison (F-07)
    path('claims/', views.claim_list, name='claim_list'),
    path('claims/manage/', views.claim_manage, name='claim_manage'),
    path('claims/manage/add/', views.claim_create, name='claim_add'),
    path('claims/manage/<int:pk>/edit/', views.claim_edit, name='claim_edit'),
    path('claims/manage/<int:pk>/delete/', views.claim_delete, name='claim_delete'),
    path('claims/<int:pk>/', views.claim_detail, name='claim_detail'),
    # Bookmarks (F-09)
    path('bookmarks/', views.bookmark_list, name='bookmark_list'),
    path('bookmarks/toggle/<str:target_type>/<int:pk>/', views.bookmark_toggle, name='bookmark_toggle'),
    # Corrections Workflow (F-08)
    path('corrections/', views.correction_list, name='correction_list'),
    path('corrections/submit/', views.correction_create, name='correction_submit'),
    path('corrections/<int:pk>/review/', views.correction_review, name='correction_review'),
]
