import uuid
from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient

from caja.models import Caja, TurnoCaja
from catalogo.models import Categoria, InventarioSucursal, Producto, VarianteProducto
from clientes.models import Cliente
from inventario.models import MovimientoKardex
from negocios.models import Sucursal, Tenant
from usuarios.models import Permiso, PermisoUsuarioOverride, Rol, Usuario
from usuarios.rbac_catalog import sincronizar_rbac
from ventas.models import Venta


class Fase3CajaYVentasTests(TestCase):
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

        self.encargado = Usuario.objects.create_user(
            username='supervisor1',
            password='password123',
            tenant=self.tenant,
            sucursal_predeterminada=self.sucursal,
            rol=Usuario.Rol.ENCARGADO,
            rol_rbac=self.rol_encargado,
        )
        self.encargado.set_pin('4321')
        self.encargado.save()

        self.cajero = Usuario.objects.create_user(
            username='cajero1',
            password='password123',
            tenant=self.tenant,
            sucursal_predeterminada=self.sucursal,
            rol=Usuario.Rol.CAJERO,
            rol_rbac=self.rol_cajero,
        )

        self.cliente = Cliente.objects.create(
            tenant=self.tenant,
            nombre='Juan Pérez',
            permite_credito=True,
            limite_credito=Decimal('500.00'),
        )

        cat = Categoria.objects.create(tenant=self.tenant, nombre='Papelería')
        prod = Producto.objects.create(tenant=self.tenant, nombre='Cuaderno Profesional', categoria=cat)
        self.variante = VarianteProducto.objects.create(
            tenant=self.tenant,
            producto=prod,
            nombre_variante='Raya 100 hojas',
            sku='CUAD-100R',
            codigo_barras='7500001112223',
            precio_compra=Decimal('30.0000'),
            precio_venta=Decimal('58.00'),  # $50 subtotal + $8 IVA (16%)
            tasa_iva=Decimal('0.1600'),
            precio_incluye_impuestos=True,
        )
        InventarioSucursal.objects.create(
            tenant=self.tenant,
            sucursal=self.sucursal,
            variante=self.variante,
            stock_actual=Decimal('20.000'),
            stock_minimo=Decimal('5.000'),
        )

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        client.credentials(HTTP_X_SUCURSAL_ID=str(self.sucursal.id))
        return client

    def test_turno_pagos_mixtos_precio_congelado_y_cierre_ciego(self):
        client_cajero = self._client(self.cajero)
        client_sup = self._client(self.encargado)

        # 1. Abrir turno con fondo inicial de $1,000
        r_open = client_cajero.post(
            '/api/caja/turnos/abrir/',
            {'caja': self.caja.id, 'fondo_inicial': '1000.00'},
            format='json',
        )
        self.assertEqual(r_open.status_code, 201, r_open.data)
        turno_id = r_open.data['id']

        # 2. Cobrar 10 cuadernos = $580.00 con pago mixto:
        #    $200 efectivo (recibe $250 -> cambio $50), $180 tarjeta, $100 transferencia, $100 crédito
        r_venta = client_cajero.post(
            '/api/ventas/',
            {
                'cliente': self.cliente.id,
                'detalles': [{'variante': self.variante.id, 'cantidad': '10.000'}],
                'pagos': [
                    {'metodo': 'efectivo', 'monto': '200.00', 'monto_recibido': '250.00'},
                    {'metodo': 'tarjeta', 'monto': '180.00', 'referencia': 'TERM-4499'},
                    {'metodo': 'transferencia', 'monto': '100.00', 'referencia': 'SPEI-001'},
                    {'metodo': 'credito', 'monto': '100.00'},
                ],
            },
            format='json',
        )
        self.assertEqual(r_venta.status_code, 201, r_venta.data)
        self.assertEqual(r_venta.data['folio'], 'VTA-000001')
        self.assertEqual(Decimal(r_venta.data['total']), Decimal('580.00'))
        self.assertEqual(Decimal(r_venta.data['subtotal']), Decimal('500.00'))
        self.assertEqual(Decimal(r_venta.data['iva_total']), Decimal('80.00'))
        self.assertEqual(Decimal(r_venta.data['cambio_entregado']), Decimal('50.00'))
        self.assertEqual(Decimal(r_venta.data['saldo_credito']), Decimal('100.00'))
        # Cajero no ve costo ni utilidad
        self.assertNotIn('utilidad_bruta', r_venta.data)

        # Stock bajó de 20 a 10 y saldo del cliente subió a $100
        inv = InventarioSucursal.objects.get(sucursal=self.sucursal, variante=self.variante)
        self.assertEqual(inv.stock_actual, Decimal('10.000'))
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.saldo_pendiente, Decimal('100.00'))

        # 3. Subimos el precio y costo en el catálogo -> la venta histórica debe permanecer congelada
        self.variante.precio_venta = Decimal('99.00')
        self.variante.precio_compra = Decimal('70.0000')
        self.variante.save()

        r_venta_sup = client_sup.get(f"/api/ventas/{r_venta.data['id']}/")
        self.assertEqual(r_venta_sup.status_code, 200)
        self.assertEqual(Decimal(r_venta_sup.data['detalles'][0]['precio_unitario']), Decimal('58.00'))
        self.assertEqual(Decimal(r_venta_sup.data['detalles'][0]['costo_unitario']), Decimal('30.0000'))
        # Utilidad histórica congelada: $500 subtotal - $300 costo = $200
        self.assertEqual(Decimal(r_venta_sup.data['utilidad_bruta']), Decimal('200.00'))

        # 4. Salida de efectivo por $150 (pago a proveedor)
        r_mov = client_cajero.post(
            '/api/caja/movimientos/',
            {'tipo': 'salida', 'monto': '150.00', 'motivo': 'Pago a repartidor de agua'},
            format='json',
        )
        self.assertEqual(r_mov.status_code, 201)

        # 5. Cierre ciego del cajero: esperado = 1000 + 200 - 150 = 1050. Contado = 1040 (faltante -10)
        r_close = client_cajero.post(
            f'/api/caja/turnos/{turno_id}/cerrar/',
            {'efectivo_contado': '1040.00'},
            format='json',
        )
        self.assertEqual(r_close.status_code, 200)
        self.assertEqual(r_close.data['estado'], 'cerrado')
        # Cierre ciego: cajero NO ve esperado ni diferencia
        self.assertNotIn('efectivo_esperado', r_close.data)
        self.assertNotIn('diferencia_efectivo', r_close.data)

        # Supervisor SÍ ve el arqueo completo
        r_arqueo = client_sup.get(f'/api/caja/turnos/{turno_id}/')
        self.assertEqual(r_arqueo.status_code, 200)
        self.assertEqual(Decimal(r_arqueo.data['efectivo_esperado']), Decimal('1050.00'))
        self.assertEqual(Decimal(r_arqueo.data['diferencia_efectivo']), Decimal('-10.00'))

    def test_tickets_en_espera_y_sync_offline_idempotente(self):
        client_cajero = self._client(self.cajero)
        client_cajero.post('/api/caja/turnos/abrir/', {'fondo_inicial': '500.00'}, format='json')

        # Guardar ticket en espera (NO debe descontar stock)
        r_wait = client_cajero.post(
            '/api/ventas/',
            {
                'en_espera': True,
                'etiqueta_espera': 'Cliente fue por lápices',
                'detalles': [{'variante': self.variante.id, 'cantidad': '2.000'}],
            },
            format='json',
        )
        self.assertEqual(r_wait.status_code, 201)
        self.assertEqual(r_wait.data['estado'], 'en_espera')
        inv = InventarioSucursal.objects.get(sucursal=self.sucursal, variante=self.variante)
        self.assertEqual(inv.stock_actual, Decimal('20.000'))

        # Cobrar ticket en espera -> ahora sí descuenta stock (20 -> 18)
        r_cobrar = client_cajero.post(
            f"/api/ventas/{r_wait.data['id']}/cobrar/",
            {'pagos': [{'metodo': 'efectivo', 'monto': '116.00', 'monto_recibido': '120.00'}]},
            format='json',
        )
        self.assertEqual(r_cobrar.status_code, 200)
        self.assertEqual(r_cobrar.data['estado'], 'completada')
        self.assertEqual(Decimal(r_cobrar.data['cambio_entregado']), Decimal('4.00'))
        inv.refresh_from_db()
        self.assertEqual(inv.stock_actual, Decimal('18.000'))

        # Sync offline por lote e idempotencia (client_uuid duplicado no descuenta dos veces)
        offline_uuid = str(uuid.uuid4())
        lote = {
            'ventas': [
                {
                    'client_uuid': offline_uuid,
                    'detalles': [{'variante': self.variante.id, 'cantidad': '3.000'}],
                    'pagos': [{'metodo': 'efectivo', 'monto': '174.00'}],
                }
            ]
        }
        r_sync1 = client_cajero.post('/api/ventas/sync-offline/', lote, format='json')
        self.assertEqual(r_sync1.status_code, 200)
        self.assertEqual(r_sync1.data['resultados'][0]['status'], 'creada')

        r_sync2 = client_cajero.post('/api/ventas/sync-offline/', lote, format='json')
        self.assertEqual(r_sync2.status_code, 200)
        self.assertEqual(r_sync2.data['resultados'][0]['status'], 'ya_existia')

        inv.refresh_from_db()
        self.assertEqual(inv.stock_actual, Decimal('15.000'))

    def test_cancelacion_requiere_autorizacion_supervisor_y_revierte_stock_y_credito(self):
        # Damos permiso granular ventas.cancelar al cajero, pero SIN ventas.autorizar_supervisor
        PermisoUsuarioOverride.objects.create(
            usuario=self.cajero,
            permiso=Permiso.objects.get(codigo='ventas.cancelar'),
            tipo=PermisoUsuarioOverride.Tipo.PERMITIR,
        )

        client_cajero = self._client(self.cajero)
        client_cajero.post('/api/caja/turnos/abrir/', {'fondo_inicial': '500.00'}, format='json')

        r_venta = client_cajero.post(
            '/api/ventas/',
            {
                'cliente': self.cliente.id,
                'detalles': [{'variante': self.variante.id, 'cantidad': '2.000'}],
                'pagos': [{'metodo': 'credito', 'monto': '116.00'}],
            },
            format='json',
        )
        venta_id = r_venta.data['id']

        # Sin supervisor debe fallar
        r_fail = client_cajero.post(
            f'/api/ventas/{venta_id}/cancelar/',
            {'motivo': 'Error de captura'},
            format='json',
        )
        self.assertEqual(r_fail.status_code, 400)

        # Con PIN válido del supervisor debe cancelar, reingresar stock y revertir crédito
        r_ok = client_cajero.post(
            f'/api/ventas/{venta_id}/cancelar/',
            {
                'motivo': 'Error de captura',
                'supervisor_username': 'supervisor1',
                'supervisor_pin': '4321',
            },
            format='json',
        )
        self.assertEqual(r_ok.status_code, 200, r_ok.data)
        self.assertEqual(r_ok.data['estado'], 'cancelada')
        self.assertTrue(Venta.objects.filter(id=venta_id).exists())

        inv = InventarioSucursal.objects.get(sucursal=self.sucursal, variante=self.variante)
        self.assertEqual(inv.stock_actual, Decimal('20.000'))
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.saldo_pendiente, Decimal('0.00'))
        self.assertEqual(
            MovimientoKardex.objects.filter(variante=self.variante, tipo=MovimientoKardex.Tipo.DEVOLUCION).count(),
            1,
        )

    def test_abono_cliente_efectivo_cuadra_en_corte_y_muestra_historial(self):
        client_cajero = self._client(self.cajero)
        client_sup = self._client(self.encargado)

        r_open = client_cajero.post('/api/caja/turnos/abrir/', {'fondo_inicial': '500.00'}, format='json')
        turno_id = r_open.data['id']

        # Venta a crédito de $116 (2 cuadernos)
        client_cajero.post(
            '/api/ventas/',
            {
                'cliente': self.cliente.id,
                'detalles': [{'variante': self.variante.id, 'cantidad': '2.000'}],
                'pagos': [{'metodo': 'credito', 'monto': '116.00'}],
            },
            format='json',
        )

        # Cliente abona $66 en efectivo -> saldo baja a $50 y debe reflejarse en caja
        r_abono = client_cajero.post(
            '/api/clientes/abonos/',
            {
                'cliente': self.cliente.id,
                'metodo': 'efectivo',
                'monto': '66.00',
                'notas': 'Abono parcial',
            },
            format='json',
        )
        self.assertEqual(r_abono.status_code, 201, r_abono.data)
        self.assertEqual(r_abono.data['folio'], 'ABO-000001')
        self.assertEqual(Decimal(r_abono.data['saldo_anterior']), Decimal('116.00'))
        self.assertEqual(Decimal(r_abono.data['saldo_nuevo']), Decimal('50.00'))

        # Historial consolidado del cliente
        r_hist = client_cajero.get(f'/api/clientes/{self.cliente.id}/historial/')
        self.assertEqual(r_hist.status_code, 200)
        self.assertEqual(len(r_hist.data['ventas']), 1)
        self.assertEqual(len(r_hist.data['abonos']), 1)

        # Cerrar turno: fondo $500 + entrada abono $66 = $566 esperado
        client_cajero.post(
            f'/api/caja/turnos/{turno_id}/cerrar/',
            {'efectivo_contado': '566.00'},
            format='json',
        )
        r_arqueo = client_sup.get(f'/api/caja/turnos/{turno_id}/')
        self.assertEqual(Decimal(r_arqueo.data['efectivo_esperado']), Decimal('566.00'))
        self.assertEqual(Decimal(r_arqueo.data['diferencia_efectivo']), Decimal('0.00'))

    def test_devolucion_parcial_con_pin_reingreso_vs_danado_y_nota_credito(self):
        # Damos permiso ventas.devolver al cajero, pero SIN ventas.autorizar_supervisor
        PermisoUsuarioOverride.objects.create(
            usuario=self.cajero,
            permiso=Permiso.objects.get(codigo='ventas.devolver'),
            tipo=PermisoUsuarioOverride.Tipo.PERMITIR,
        )
        client_cajero = self._client(self.cajero)
        client_cajero.post('/api/caja/turnos/abrir/', {'fondo_inicial': '500.00'}, format='json')

        # Venta de 4 cuadernos ($232.00) pagados en efectivo -> stock 20 -> 16
        r_venta = client_cajero.post(
            '/api/ventas/',
            {
                'cliente': self.cliente.id,
                'detalles': [{'variante': self.variante.id, 'cantidad': '4.000'}],
                'pagos': [{'metodo': 'efectivo', 'monto': '232.00'}],
            },
            format='json',
        )
        venta_id = r_venta.data['id']
        det_id = r_venta.data['detalles'][0]['id']

        # Intento de devolución sin PIN de supervisor -> debe fallar (400)
        r_fail = client_cajero.post(
            '/api/ventas/devoluciones/',
            {
                'venta': venta_id,
                'motivo': 'Cliente cambió de opinión',
                'resolucion': 'nota_credito',
                'detalles': [{'detalle_venta': det_id, 'cantidad': '1.000', 'estado_producto': 'buen_estado'}],
            },
            format='json',
        )
        self.assertEqual(r_fail.status_code, 400)

        # Devolución parcial con PIN supervisor: 1 en buen estado (reingresa) + 1 dañado (NO reingresa)
        # Resolución: nota_credito -> suma $116.00 a saldo_a_favor del cliente
        r_dev = client_cajero.post(
            '/api/ventas/devoluciones/',
            {
                'venta': venta_id,
                'motivo': '1 sin abrir y 1 con pasta rota',
                'resolucion': 'nota_credito',
                'supervisor_username': 'supervisor1',
                'supervisor_pin': '4321',
                'detalles': [
                    {'detalle_venta': det_id, 'cantidad': '1.000', 'estado_producto': 'buen_estado'},
                    {'detalle_venta': det_id, 'cantidad': '1.000', 'estado_producto': 'danado'},
                ],
            },
            format='json',
        )
        self.assertEqual(r_dev.status_code, 201, r_dev.data)
        self.assertEqual(r_dev.data['folio'], 'DEV-000001')
        self.assertEqual(Decimal(r_dev.data['total_devuelto']), Decimal('116.00'))

        # Stock pasó de 16 -> 17 (solo reingresó el que estaba en buen estado)
        inv = InventarioSucursal.objects.get(sucursal=self.sucursal, variante=self.variante)
        self.assertEqual(inv.stock_actual, Decimal('17.000'))

        # Cliente tiene $116 de saldo a favor y venta quedó en devuelta_parcial
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.saldo_a_favor, Decimal('116.00'))
        venta_obj = Venta.objects.get(id=venta_id)
        self.assertEqual(venta_obj.estado, Venta.Estado.DEVUELTA_PARCIAL)

    def test_tickets_escpos_y_pdf_58mm_y_80mm(self):
        client_cajero = self._client(self.cajero)
        client_cajero.post('/api/caja/turnos/abrir/', {'fondo_inicial': '500.00'}, format='json')
        r_venta = client_cajero.post(
            '/api/ventas/',
            {
                'detalles': [{'variante': self.variante.id, 'cantidad': '1.000'}],
                'pagos': [{'metodo': 'efectivo', 'monto': '58.00', 'monto_recibido': '100.00'}],
            },
            format='json',
        )
        venta_id = r_venta.data['id']

        # ESC/POS 58mm (32 columnas)
        r_58 = client_cajero.get(f'/api/ventas/{venta_id}/ticket/?ancho=58')
        self.assertEqual(r_58.status_code, 200)
        self.assertEqual(r_58.data['columnas'], 32)
        self.assertIn('VTA-000001', r_58.data['texto_plano'])
        self.assertTrue(len(r_58.data['escpos_base64']) > 20)

        # PDF 80mm válido (%PDF)
        r_pdf = client_cajero.get(f'/api/ventas/{venta_id}/ticket-pdf/?ancho=80')
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(r_pdf.content.startswith(b'%PDF'))

