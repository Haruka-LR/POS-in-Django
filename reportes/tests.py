from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient

from caja.models import Caja
from catalogo.models import Categoria, InventarioSucursal, Producto, VarianteProducto
from negocios.models import Sucursal, Tenant
from usuarios.models import Rol, Usuario
from usuarios.rbac_catalog import sincronizar_rbac


class Fase5ReportesDashboardTests(TestCase):
    def setUp(self):
        sincronizar_rbac()
        self.rol_admin = Rol.objects.get(codigo='administrador', tenant__isnull=True)
        self.rol_encargado = Rol.objects.get(codigo='encargado', tenant__isnull=True)
        self.rol_cajero = Rol.objects.get(codigo='cajero', tenant__isnull=True)

        self.tenant = Tenant.objects.create(nombre='Papelería Rosy')
        self.sucursal = Sucursal.objects.create(
            tenant=self.tenant, nombre='Matriz', codigo='SUC-01', es_matriz=True
        )
        self.caja = Caja.objects.create(
            tenant=self.tenant, sucursal=self.sucursal, nombre='Caja 1', codigo='CAJA-01'
        )
        self.admin = Usuario.objects.create_user(
            username='admin_rep',
            password='password123',
            tenant=self.tenant,
            sucursal_predeterminada=self.sucursal,
            rol=Usuario.Rol.ADMIN,
            rol_rbac=self.rol_admin,
        )
        # Encargado tiene reportes.ver_dashboard, pero NO tiene reportes.ver_utilidad
        self.encargado = Usuario.objects.create_user(
            username='enc_rep',
            password='password123',
            tenant=self.tenant,
            sucursal_predeterminada=self.sucursal,
            rol=Usuario.Rol.ENCARGADO,
            rol_rbac=self.rol_encargado,
        )
        self.cajero = Usuario.objects.create_user(
            username='caj_rep',
            password='password123',
            tenant=self.tenant,
            sucursal_predeterminada=self.sucursal,
            rol=Usuario.Rol.CAJERO,
            rol_rbac=self.rol_cajero,
        )

        cat = Categoria.objects.create(tenant=self.tenant, nombre='General')
        prod = Producto.objects.create(tenant=self.tenant, nombre='Pluma Azul', categoria=cat)
        self.var = VarianteProducto.objects.create(
            tenant=self.tenant,
            producto=prod,
            sku='PLU-01',
            precio_compra=Decimal('5.0000'),
            precio_venta=Decimal('11.60'),  # $10 subtotal + $1.60 IVA
            tasa_iva=Decimal('0.1600'),
        )
        InventarioSucursal.objects.create(
            tenant=self.tenant,
            sucursal=self.sucursal,
            variante=self.var,
            stock_actual=Decimal('50.000'),
            stock_minimo=Decimal('10.000'),
        )

    def _client(self, user):
        c = APIClient()
        c.force_authenticate(user=user)
        c.credentials(HTTP_X_SUCURSAL_ID=str(self.sucursal.id))
        return c

    def test_dashboard_operativo_y_control_granular_de_utilidad(self):
        client_admin = self._client(self.admin)
        client_enc = self._client(self.encargado)
        client_caj = self._client(self.cajero)

        # Abrir turno y hacer 2 ventas (10 plumas = $116 y 5 plumas = $58 -> total $174)
        client_admin.post('/api/caja/turnos/abrir/', {'fondo_inicial': '200.00'}, format='json')
        client_admin.post(
            '/api/ventas/',
            {
                'detalles': [{'variante': self.var.id, 'cantidad': '10.000'}],
                'pagos': [{'metodo': 'efectivo', 'monto': '116.00'}],
            },
            format='json',
        )
        client_admin.post(
            '/api/ventas/',
            {
                'detalles': [{'variante': self.var.id, 'cantidad': '5.000'}],
                'pagos': [{'metodo': 'tarjeta', 'monto': '58.00'}],
            },
            format='json',
        )

        # Cajero NO tiene permiso reportes.ver_dashboard -> 403
        self.assertEqual(client_caj.get('/api/reportes/dashboard/').status_code, 403)

        # Encargado SÍ ve dashboard, pero NO ve utilidad bruta ni costo vendido
        r_enc = client_enc.get('/api/reportes/dashboard/')
        self.assertEqual(r_enc.status_code, 200)
        self.assertEqual(r_enc.data['resumen']['numero_tickets'], 2)
        self.assertEqual(Decimal(r_enc.data['resumen']['ventas_brutas']), Decimal('174.00'))
        self.assertEqual(Decimal(r_enc.data['resumen']['ticket_promedio']), Decimal('87.00'))
        self.assertNotIn('utilidad_bruta_estimada', r_enc.data['resumen'])
        self.assertNotIn('utilidad_estimada', r_enc.data['top_productos'][0])

        # Admin SÍ ve utilidad bruta ($150 subtotal - $75 costo = $75 -> 50% margen)
        r_adm = client_admin.get('/api/reportes/dashboard/')
        self.assertEqual(r_adm.status_code, 200)
        self.assertEqual(Decimal(r_adm.data['resumen']['utilidad_bruta_estimada']), Decimal('75.00'))
        self.assertEqual(Decimal(r_adm.data['resumen']['margen_bruto_porcentaje']), Decimal('50.00'))
        self.assertIsNotNone(r_adm.data['horas_pico']['hora_pico'])
        self.assertEqual(r_adm.data['top_productos'][0]['sku'], 'PLU-01')
