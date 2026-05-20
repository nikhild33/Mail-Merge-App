from django.urls import path
from . import views 
from django.contrib.auth import views as auth_views

urlpatterns = [

    path("upload/", views.upload_template, name="upload_template"),
    path("existing/", views.existing_template, name="existing_template"),
    path('fill-fields/<int:template_id>/', views.fill_fields, name='fill_fields'),

    path('multi-merge/', views.multi_merge_category, name='multi_merge_category'),
    path('multi-merge/templates/', views.multi_merge_templates, name='multi_merge_templates'),
    path('multi-merge/load/', views.multi_merge_load, name='multi_merge_load'),

    path('overview/', views.overview, name='overview'),


    # Connected Templates — Group Merge Flow
    path('group/<int:group_id>/next/<int:source_doc_id>/', views.group_next_template, name='group_next_template'),
    path('doc-chain/<int:source_doc_id>/', views.doc_chain_history, name='doc_chain_history'),

    # Group Management
    path('groups/', views.manage_groups, name='manage_groups'),
    path('groups/<int:group_id>/delete/', views.delete_group, name='delete_group'),
    path('groups/<int:group_id>/rename/', views.rename_group, name='rename_group'),
    path('groups/<int:group_id>/remove-template/<int:template_id>/', views.remove_template_from_group, name='remove_template_from_group'),

    # Archive / Unarchive
    path('bulk-action/', views.bulk_template_action, name='bulk_template_action'),
    path('archived/', views.archived_templates, name='archived_templates'),
]