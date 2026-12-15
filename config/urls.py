from django.urls import path, include

urlpatterns = [
    path('api/', include('negocios.urls')),
    path('api/', include('usuarios.urls')),
    path('api/', include('clientes.urls')),
    path('api/', include('catalogo.urls')),
    path('api/', include('inventario.urls')),
    path('api/', include('caja.urls')),
    path('api/', include('ventas.urls')),
]




