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
    


]