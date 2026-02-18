from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),

    path("upload/", views.upload_template, name="upload_template"),
    path("existing/", views.existing_template, name="existing_template"),
    path('fill-fields/<int:template_id>/', views.fill_fields, name='fill_fields'),
    path('delete-template/<int:pk>/', views.delete_template, name='delete_template'),
    

    path('history/', views.merge_history, name='merge_history'),
    path('history/<int:doc_id>/', views.merge_history_detail, name='merge_history_detail'),
    path('history/download/<int:doc_id>/', views.download_merged_document, name='download_merged_document'),
    path('history/delete/<int:doc_id>/', views.delete_merged_document, name='delete_merged_document'),
    path('history/<int:doc_id>/download/<int:file_index>/', views.download_individual_file, name='download_individual_file'),
    path('history/<int:doc_id>/view/<int:file_index>/', views.view_individual_file, name='view_individual_file'),
    path('history/<int:doc_id>/delete/<int:file_index>/', views.delete_individual_file, name='delete_individual_file'),
]