from django.urls import path
from . import views 
from django.contrib.auth import views as auth_views

urlpatterns = [
    

    path("upload/", views.upload_template, name="upload_template"),
    path("existing/", views.existing_template, name="existing_template"),
    path('fill-fields/<int:template_id>/', views.fill_fields, name='fill_fields'),
    


]