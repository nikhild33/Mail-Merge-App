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

    # Group History
    path('group-history/', views.group_history, name='group_history'),

    # Connected Templates — Group Merge Flow
    path('group/<int:group_id>/next/<int:source_doc_id>/', views.group_next_template, name='group_next_template'),
    path('doc-chain/<int:source_doc_id>/', views.doc_chain_history, name='doc_chain_history'),
    path('group/<int:group_id>/bulk-next/', views.group_bulk_next, name='group_bulk_next'),
    path('group/<int:group_id>/bulk-generate/', views.group_bulk_generate, name='group_bulk_generate'),

]