from django.urls import path
from .views import DashboardOperativoView

urlpatterns = [
    path('reportes/dashboard/', DashboardOperativoView.as_view(), name='reportes-dashboard'),
]
