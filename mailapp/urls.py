from django.urls import path
from . import views 
from django.contrib.auth import views as auth_views

urlpatterns = [
    
    path('register/', views.register_view, name='register'),
    path('', views.dashboard, name='dashboard'),
    path('logout/',auth_views.LogoutView.as_view(),name="logout"),


    path('delete-template/<int:pk>/', views.delete_template, name='delete_template'),
    path('fill-single/<int:template_id>/', views.fill_single_document, name='fill_single_document'),

    path('template/<int:template_id>/presets/', views.manage_field_presets, name='manage_field_presets'),
    path('preset/delete/<int:preset_id>/', views.delete_preset, name='delete_preset'),
    path('preset/update/<int:preset_id>/', views.update_preset, name='update_preset'),
    path('field/<int:field_id>/presets/edit/', views.edit_field_presets, name='edit_field_presets'),

    path('history/', views.merge_history, name='merge_history'),
    path('history/<int:doc_id>/', views.merge_history_detail, name='merge_history_detail'),
    path('history/download/<int:doc_id>/', views.download_merged_document, name='download_merged_document'),
    path('history/delete/<int:doc_id>/', views.delete_merged_document, name='delete_merged_document'),
    path('history/<int:doc_id>/download/<int:file_index>/', views.download_individual_file, name='download_individual_file'),
    path('history/<int:doc_id>/view/<int:file_index>/', views.view_individual_file, name='view_individual_file'),
    path('history/<int:doc_id>/delete/<int:file_index>/', views.delete_individual_file, name='delete_individual_file'),
]