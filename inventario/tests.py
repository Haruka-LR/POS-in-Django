import uuid
from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient

from catalogo.models import Categoria, InventarioSucursal, Producto, VarianteProducto
from inventario.models import Compra, MovimientoKardex, Proveedor
from negocios.models import Sucursal, Tenant
from usuarios.models import Permiso, PermisoUsuarioOverride, Rol, Usuario
from usuarios.rbac_catalog import sincronizar_rbac


class Fase2RBACInventarioCatalogoTests(TestCase):
    def setUp(self):
        sincronizar_rbac()
        self.rol_admin = Rol.objects.get(codigo='administrador', tenant__isnull=True)
        self.rol_encargado = Rol.objects.get(codigo='encargado', tenant__isnull=True)
        self.rol_cajero = Rol.objects.get(codigo='cajero', tenant__isnull=True)

        self.tenant_a = Tenant.objects.create(nombre='Papelería Rosy', rfc='PROS010101AAA')
        self.sucursal_1 = Sucursal.objects.create(
            tenant=self.tenant_a, nombre='Matriz Centro', codigo='SUC-01', es_matriz=True
        )
        self.sucursal_2 = Sucursal.objects.create(
            tenant=self.tenant_a, nombre='Sucursal Norte', codigo='SUC-02'
        )

        self.tenant_b = Tenant.objects.create(nombre='Otro Negocio')
        self.sucursal_b = Sucursal.objects.create(
            tenant=self.tenant_b, nombre='Matriz B', codigo='SUC-B1', es_matriz=True
        )

        self.admin = Usuario.objects.create_user(
            username='admin_a',
            password='password123',
            tenant=self.tenant_a,
            sucursal_predeterminada=self.sucursal_1,
            rol=Usuario.Rol.ADMIN,
            rol_rbac=self.rol_admin,
        )
        self.cajero = Usuario.objects.create_user(
            username='cajero_a',
            password='password123',
            tenant=self.tenant_a,
            sucursal_predeterminada=self.sucursal_1,
            rol=Usuario.Rol.CAJERO,
            rol_rbac=self.rol_cajero,
        )
        self.cajero.sucursales_permitidas.set([self.sucursal_1, self.sucursal_2])

        self.admin_b = Usuario.objects.create_user(
            username='admin_b',
            password='password123',
            tenant=self.tenant_b,
            sucursal_predeterminada=self.sucursal_b,
            rol=Usuario.Rol.ADMIN,
            rol_rbac=self.rol_admin,
        )

        self.categoria = Categoria.objects.create(tenant=self.tenant_a, nombre='Accesorios')
        self.producto = Producto.objects.create(
            tenant=self.tenant_a,
            nombre='Cable USB-C',
            categoria=self.categoria,
            maneja_variantes=True,
        )
        self.variante = VarianteProducto.objects.create(
            tenant=self.tenant_a,
            producto=self.producto,
            nombre_variante='1 Metro Negro',
            atributos={'largo': '1m', 'color': 'Negro'},
            sku='CAB-USBC-1M',
            codigo_barras='7501234567890',
            precio_compra=Decimal('100.0000'),
            precio_venta=Decimal('174.00'),
            tasa_iva=Decimal('0.1600'),
        )
        InventarioSucursal.objects.create(
            tenant=self.tenant_a,
            sucursal=self.sucursal_1,
            variante=self.variante,
            stock_actual=Decimal('10.000'),
            stock_minimo=Decimal('5.000'),
        )
        self.proveedor = Proveedor.objects.create(
            tenant=self.tenant_a,
            nombre='Distribuidora Tech',
        )

    def _client_para(self, user, sucursal=None):
        client = APIClient()
        client.force_authenticate(user=user)
        if sucursal:
            client.credentials(HTTP_X_SUCURSAL_ID=str(sucursal.id))
        return client

    def test_rbac_granular_oculta_costos_y_soporta_overrides_por_sucursal(self):
        client_cajero = self._client_para(self.cajero, self.sucursal_1)

        # Cajero puede ver variantes, pero NO debe ver precio_compra ni margen
        resp = client_cajero.get(f'/api/catalogo/variantes/{self.variante.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('precio_compra', resp.data)
        self.assertNotIn('margen_porcentaje', resp.data)

        # Cajero NO puede crear productos
        resp_crear = client_cajero.post('/api/catalogo/categorias/', {'nombre': 'Nueva'})
        self.assertEqual(resp_crear.status_code, 403)

        # Override por sucursal: permitimos productos.ver_costo solo en sucursal_2
        perm_costo = Permiso.objects.get(codigo='productos.ver_costo')
        PermisoUsuarioOverride.objects.create(
            usuario=self.cajero,
            permiso=perm_costo,
            sucursal=self.sucursal_2,
            tipo=PermisoUsuarioOverride.Tipo.PERMITIR,
        )

        self.assertFalse(self.cajero.tiene_permiso('productos.ver_costo', sucursal=self.sucursal_1))
        self.assertTrue(self.cajero.tiene_permiso('productos.ver_costo', sucursal=self.sucursal_2))

        client_cajero_suc2 = self._client_para(self.cajero, self.sucursal_2)
        resp_suc2 = client_cajero_suc2.get(f'/api/catalogo/variantes/{self.variante.id}/')
        self.assertEqual(resp_suc2.status_code, 200)
        self.assertIn('precio_compra', resp_suc2.data)
        self.assertEqual(Decimal(resp_suc2.data['precio_compra']), Decimal('100.0000'))

    def test_aislamiento_multitenant(self):
        client_b = self._client_para(self.admin_b, self.sucursal_b)
        resp = client_b.get('/api/catalogo/variantes/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 0)

    def test_compra_confirmada_actualiza_stock_y_costo_promedio_y_cancela_sin_borrar(self):
        client_admin = self._client_para(self.admin, self.sucursal_1)

        # Tenemos 10 unidades a $100. Compramos 10 unidades a $140 -> costo promedio esperado = $120.0000
        payload = {
            'proveedor': self.proveedor.id,
            'numero_factura': 'FAC-9901',
            'confirmar_inmediatamente': True,
            'detalles': [
                {
                    'variante': self.variante.id,
                    'cantidad': '10.000',
                    'costo_unitario': '140.0000',
                    'tasa_iva': '0.1600',
                }
            ],
        }
        resp = client_admin.post('/api/inventario/compras/', payload, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['estado'], 'confirmada')
        self.assertEqual(resp.data['folio'], 'CMP-000001')

        self.variante.refresh_from_db()
        inv = InventarioSucursal.objects.get(sucursal=self.sucursal_1, variante=self.variante)
        self.assertEqual(inv.stock_actual, Decimal('20.000'))
        self.assertEqual(self.variante.precio_compra, Decimal('120.0000'))

        # Cancelar compra (sin motivo falla, con motivo revierte stock y nunca borra físicamente)
        compra_id = resp.data['id']
        resp_fail = client_admin.post(f'/api/inventario/compras/{compra_id}/cancelar/', {}, format='json')
        self.assertEqual(resp_fail.status_code, 400)

        resp_cancel = client_admin.post(
            f'/api/inventario/compras/{compra_id}/cancelar/',
            {'motivo': 'Factura duplicada por error'},
            format='json',
        )
        self.assertEqual(resp_cancel.status_code, 200)
        self.assertEqual(resp_cancel.data['estado'], 'cancelada')
        self.assertTrue(Compra.objects.filter(id=compra_id).exists())

        inv.refresh_from_db()
        self.assertEqual(inv.stock_actual, Decimal('10.000'))
        self.assertEqual(MovimientoKardex.objects.filter(variante=self.variante).count(), 2)

    def test_merma_idempotente_alertas_stock_y_sync_offline(self):
        client_admin = self._client_para(self.admin, self.sucursal_1)

        # Merma de 6 piezas (10 -> 4, debajo del stock mínimo de 5)
        op_uuid = str(uuid.uuid4())
        payload = {
            'client_uuid': op_uuid,
            'variante': self.variante.id,
            'tipo': 'merma',
            'cantidad': '6.000',
            'motivo': 'Empaque roto en almacén',
        }
        r1 = client_admin.post('/api/inventario/ajustes/', payload, format='json')
        self.assertEqual(r1.status_code, 201)
        # Reintento offline con mismo client_uuid NO debe volver a descontar
        r2 = client_admin.post('/api/inventario/ajustes/', payload, format='json')
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r1.data['id'], r2.data['id'])

        inv = InventarioSucursal.objects.get(sucursal=self.sucursal_1, variante=self.variante)
        self.assertEqual(inv.stock_actual, Decimal('4.000'))

        # Alerta de stock bajo debe reportar la variante
        resp_alertas = client_admin.get('/api/catalogo/alertas-stock/')
        self.assertEqual(resp_alertas.status_code, 200)
        self.assertEqual(resp_alertas.data['total_alertas'], 1)
        self.assertEqual(resp_alertas.data['alertas'][0]['sku'], 'CAB-USBC-1M')

        # Búsqueda instantánea por código de barras (match exacto)
        resp_busq = client_admin.get('/api/catalogo/buscar/?q=7501234567890')
        self.assertEqual(resp_busq.status_code, 200)
        self.assertTrue(resp_busq.data['match_exacto'])
        self.assertEqual(len(resp_busq.data['resultados']), 1)

        # Sync offline inicial + delta tras soft delete
        resp_sync1 = client_admin.get('/api/catalogo/sync/')
        self.assertEqual(resp_sync1.status_code, 200)
        self.assertTrue(resp_sync1.data['full_sync'])
        self.assertEqual(resp_sync1.data['total'], 1)
        server_time = resp_sync1.data['server_time']

        # Soft delete de la variante
        resp_del = client_admin.delete(f'/api/catalogo/variantes/{self.variante.id}/')
        self.assertEqual(resp_del.status_code, 204)
        self.assertTrue(VarianteProducto.objects.filter(id=self.variante.id, activo=False).exists())

        # Delta sync debe reportar el cambio con activo=False para limpiar IndexedDB
        resp_sync2 = client_admin.get(f'/api/catalogo/sync/?desde={server_time}')
        self.assertEqual(resp_sync2.status_code, 200)
        self.assertFalse(resp_sync2.data['full_sync'])
        self.assertEqual(resp_sync2.data['total'], 1)
        self.assertFalse(resp_sync2.data['items'][0]['activo'])
