"""
URL configuration for reconnect project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.http import Http404
from django.views.static import serve
from website.admin_views import analytics_report, newsletter_export
from .health import health

def serve_media(request, path):
    if not settings.DEBUG:
        raise Http404
    return serve(request, path, document_root=settings.MEDIA_ROOT)


urlpatterns = [
    path('healthz/', health, name='health'),
    # Must come before the admin urls so it is not swallowed by the admin catch-all
    path('backdoor/newsletter/', admin.site.admin_view(newsletter_export), name='newsletter_export'),
    path('backdoor/analytics-reports/', admin.site.admin_view(analytics_report), name='analytics_report'),
    path('backdoor/', admin.site.urls),
    path('', include('website.urls')),
    re_path(r'^media/(?P<path>.*)$', serve_media),
]
