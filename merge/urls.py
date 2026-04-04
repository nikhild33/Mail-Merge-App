
from django.contrib import admin
from django.urls import path,include
from django.conf import settings
from django.conf.urls.static import static
from mailapp.views import RoleLoginView

urlpatterns = [
    path('accounts/login/', RoleLoginView.as_view(), name='login'),
    path("accounts/",include('django.contrib.auth.urls')),
    path('admin/', admin.site.urls),
    path('',include('mailapp.urls')),
    path('',include('template.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)