from django.urls import path, include

urlpatterns = [
    path('api/', include('usuarios.urls')),
    path('api/', include('clientes.urls')),
]


