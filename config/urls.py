from django.contrib import admin
from django.urls import path, include
from usuarios.views import usuario, registro

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('clientes.urls')),
    path('usuario/', usuario),
    path('usuario/a_login/', registro),
    #path('usuario/<str:nombre>/', usuario),
]
