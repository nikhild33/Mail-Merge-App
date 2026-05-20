from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    path('delete-template/<int:pk>/', views.delete_template, name='delete_template'),
    path('fill-single/<int:template_id>/', views.fill_single_document, name='fill_single_document'),

    path('template/<int:template_id>/presets/', views.manage_field_presets, name='manage_field_presets'),
    path('preset/delete/<int:preset_id>/', views.delete_preset, name='delete_preset'),
    path('preset/update/<int:preset_id>/', views.update_preset, name='update_preset'),
    path('field/<int:field_id>/presets/edit/', views.edit_field_presets, name='edit_field_presets'),

    path('history/duplicate/<int:doc_id>/', views.duplicate_merge, name='duplicate_merge'),

    path('history/', views.merge_history, name='merge_history'),
    path('history/<int:doc_id>/', views.merge_history_detail, name='merge_history_detail'),
    path('history/download/<int:doc_id>/', views.download_merged_document, name='download_merged_document'),
    path('history/delete/<int:doc_id>/', views.delete_merged_document, name='delete_merged_document'),
    path('history/preview/<int:doc_id>/', views.preview_merged_document, name='preview_merged_document'),
    path('history/<int:doc_id>/update-fields/', views.update_merged_field, name='update_merged_field'),

    path('template/<int:template_id>/preview/', views.preview_template, name='preview_template'),
    path('template/<int:template_id>/preview-inner/', views.preview_template_inner, name='preview_template_inner'),

    path('users/', views.manage_users, name='manage_users'),

    path('create-admin/', views.public_admin_create, name='public_admin_create'),

    # Public pages (no login required)
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/', views.reset_password_otp, name='reset_password_otp'),

    # Email send + confirm
    path('history/send/<int:doc_id>/', views.send_document_email, name='send_document_email'),
    path('history/send/<int:doc_id>/confirm/', views.send_document_email_confirm, name='send_document_email_confirm'),

    # Draft — save / delete
    path('history/send/<int:doc_id>/draft/save/', views.save_email_draft, name='save_email_draft'),
    path('history/send/<int:doc_id>/draft/delete/', views.delete_email_draft, name='delete_email_draft'),

    # Email history + drafts list
    path('email-history/', views.email_history, name='email_history'),
    path('email-log/<int:log_id>/doc-html/', views.email_log_doc_preview, name='email_log_doc_html'),
    path('email-drafts/', views.email_drafts, name='email_drafts'),

    # Email account management (admin only)
    path('email-accounts/', views.manage_email_accounts, name='manage_email_accounts'),
    path('email-accounts/add/', views.email_account_add, name='email_account_add'),
    path('email-accounts/<int:account_id>/edit/', views.email_account_edit, name='email_account_edit'),
    path('email-accounts/<int:account_id>/delete/', views.email_account_delete, name='email_account_delete'),
    path('email-accounts/<int:account_id>/toggle/', views.email_account_toggle, name='email_account_toggle'),
    path('email-accounts/<int:account_id>/test/', views.email_account_test, name='email_account_test'),
]