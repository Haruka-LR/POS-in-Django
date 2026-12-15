from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from caja.models import TurnoCaja
from catalogo.models import InventarioSucursal, VarianteProducto
from clientes.models import Cliente
from inventario.models import MovimientoKardex
from inventario.services import registrar_movimiento_kardex
from .models import DetalleDevolucion, DetalleVenta, Devolucion, PagoVenta, Venta


def _q2(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def generar_folio_venta(sucursal) -> str:
    """Genera folio consecutivo sin huecos por sucursal (VTA-000001)."""
    ultima = (
        Venta.objects.select_for_update()
        .filter(sucursal=sucursal)
        .order_by('-id')
        .first()
    )
    siguiente = 1
    if ultima and ultima.folio.startswith('VTA-'):
        try:
            siguiente = int(ultima.folio.split('-')[-1]) + 1
        except ValueError:
            siguiente = Venta.objects.filter(sucursal=sucursal).count() + 1
    return f'VTA-{siguiente:06d}'


def _calcular_detalles_y_totales(sucursal, items_data: list[dict], permitir_precio_custom: bool = False):
    """
    Calcula y congela precios, costos e impuestos para cada partida.
    """
    variantes_ids = [item['variante'].id for item in items_data]
    inventarios_map = {
        inv.variante_id: inv
        for inv in InventarioSucursal.objects.filter(
            sucursal=sucursal,
            variante_id__in=variantes_ids,
        )
    }

    detalles = []
    subtotal_acum = Decimal('0.00')
    descuento_acum = Decimal('0.00')
    iva_acum = Decimal('0.00')
    ieps_acum = Decimal('0.00')
    total_acum = Decimal('0.00')
    costo_acum = Decimal('0.00')

    for item in items_data:
        variante: VarianteProducto = item['variante']
        if variante.tenant_id != sucursal.tenant_id:
            raise ValidationError(
                {'detalles': f'El producto {variante.sku} no pertenece a tu negocio.'}
            )
        if not variante.activo or not variante.producto.activo:
            if not permitir_precio_custom:
                raise ValidationError(
                    {'detalles': f'El producto {variante.nombre_completo} está inactivo.'}
                )

        cantidad = item['cantidad']
        if cantidad <= Decimal('0'):
            raise ValidationError({'detalles': 'La cantidad debe ser mayor a cero.'})

        inv = inventarios_map.get(variante.id)
        precio_catalogo = inv.precio_efectivo if inv else variante.precio_venta

        if permitir_precio_custom and item.get('precio_unitario') is not None:
            precio_unitario = _q2(item['precio_unitario'])
        else:
            precio_unitario = _q2(precio_catalogo)

        descuento = _q2(item.get('descuento') or Decimal('0.00'))
        bruto_sin_desc = _q2(cantidad * precio_unitario)
        if descuento < Decimal('0.00') or descuento > bruto_sin_desc:
            raise ValidationError(
                {'detalles': f'Descuento inválido para {variante.nombre_completo}.'}
            )
        bruto = bruto_sin_desc - descuento

        tasa_iva = variante.tasa_iva
        tasa_ieps = variante.tasa_ieps
        incluye_imp = variante.precio_incluye_impuestos

        if incluye_imp:
            factor = Decimal('1.0000') + tasa_iva + tasa_ieps
            subtotal_linea = _q2(bruto / factor) if factor > 0 else bruto
            if tasa_ieps > 0:
                iva_monto = _q2(subtotal_linea * tasa_iva)
                ieps_monto = bruto - subtotal_linea - iva_monto
            else:
                iva_monto = bruto - subtotal_linea
                ieps_monto = Decimal('0.00')
            total_linea = bruto
        else:
            subtotal_linea = bruto
            iva_monto = _q2(subtotal_linea * tasa_iva)
            ieps_monto = _q2(subtotal_linea * tasa_ieps)
            total_linea = subtotal_linea + iva_monto + ieps_monto

        costo_unitario = variante.precio_compra
        costo_total_linea = _q2(cantidad * costo_unitario)
        utilidad_linea = _q2(subtotal_linea - costo_total_linea)

        subtotal_acum += subtotal_linea
        descuento_acum += descuento
        iva_acum += iva_monto
        ieps_acum += ieps_monto
        total_acum += total_linea
        costo_acum += costo_total_linea

        detalles.append(
            DetalleVenta(
                variante=variante,
                nombre_producto_snapshot=variante.nombre_completo,
                sku_snapshot=variante.sku,
                unidad_medida_snapshot=variante.producto.unidad_medida,
                cantidad=cantidad,
                precio_unitario=precio_unitario,
                costo_unitario=costo_unitario,
                descuento=descuento,
                tasa_iva=tasa_iva,
                tasa_ieps=tasa_ieps,
                precio_incluye_impuestos=incluye_imp,
                subtotal_sin_impuestos=subtotal_linea,
                iva_monto=iva_monto,
                ieps_monto=ieps_monto,
                total_linea=total_linea,
                costo_total_linea=costo_total_linea,
                utilidad_linea=utilidad_linea,
            )
        )

    totales = {
        'subtotal': subtotal_acum,
        'descuento_total': descuento_acum,
        'iva_total': iva_acum,
        'ieps_total': ieps_acum,
        'total': total_acum,
        'costo_total': costo_acum,
        'utilidad_bruta': _q2(subtotal_acum - costo_acum),
    }
    return detalles, totales


def _validar_y_aplicar_pagos(
    *,
    venta: Venta,
    pagos_data: list[dict],
    cliente: Cliente | None,
):
    if not pagos_data:
        raise ValidationError({'pagos': 'Debes registrar al menos un método de pago.'})

    total_pagos = Decimal('0.00')
    cambio_total = Decimal('0.00')
    credito_total = Decimal('0.00')
    pagos_objs = []

    for p in pagos_data:
        metodo = p['metodo']
        monto = _q2(p['monto'])
        if monto <= Decimal('0.00'):
            raise ValidationError({'pagos': 'Cada monto de pago debe ser mayor a cero.'})

        monto_recibido = p.get('monto_recibido')
        cambio = Decimal('0.00')

        if metodo == PagoVenta.Metodo.EFECTIVO:
            if monto_recibido is None:
                monto_recibido = monto
            else:
                monto_recibido = _q2(monto_recibido)
                if monto_recibido < monto:
                    raise ValidationError(
                        {'pagos': 'El monto recibido en efectivo no puede ser menor al monto a pagar.'}
                    )
            cambio = _q2(monto_recibido - monto)
            cambio_total += cambio
        elif metodo == PagoVenta.Metodo.CREDITO:
            credito_total += monto
            monto_recibido = monto
        else:
            monto_recibido = monto

        total_pagos += monto
        pagos_objs.append(
            PagoVenta(
                venta=venta,
                metodo=metodo,
                monto=monto,
                monto_recibido=monto_recibido,
                cambio=cambio,
                referencia=(p.get('referencia') or '').strip(),
            )
        )

    if total_pagos != venta.total:
        raise ValidationError(
            {
                'pagos': (
                    f'La suma de los pagos (${total_pagos}) debe ser exactamente igual '
                    f'al total de la venta (${venta.total}).'
                )
            }
        )

    if credito_total > Decimal('0.00'):
        if cliente is None:
            raise ValidationError(
                {'cliente': 'Para pagar a crédito/fiado debes seleccionar un cliente.'}
            )
        cliente_locked = Cliente.objects.select_for_update().get(pk=cliente.pk)
        if not cliente_locked.activo or not cliente_locked.permite_credito:
            raise ValidationError(
                {'cliente': f'El cliente {cliente_locked.nombre} no tiene crédito habilitado.'}
            )
        if cliente_locked.credito_disponible < credito_total:
            raise ValidationError(
                {
                    'cliente': (
                        f'Crédito insuficiente para {cliente_locked.nombre}. '
                        f'Disponible: ${cliente_locked.credito_disponible}, solicitado: ${credito_total}.'
                    )
                }
            )
        cliente_locked.saldo_pendiente = _q2(cliente_locked.saldo_pendiente + credito_total)
        cliente_locked.save(update_fields=['saldo_pendiente', 'actualizado_en'])

    PagoVenta.objects.bulk_create(pagos_objs)
    return total_pagos, cambio_total, credito_total


def _descontar_inventario_venta(venta: Venta, detalles: list[DetalleVenta], usuario, permitir_negativo: bool = False):
    for det in detalles:
        if det.variante.producto.es_servicio:
            continue
        registrar_movimiento_kardex(
            sucursal=venta.sucursal,
            variante=det.variante,
            tipo=MovimientoKardex.Tipo.VENTA,
            cantidad=det.cantidad,
            usuario=usuario,
            costo_unitario=det.costo_unitario,
            motivo=f'Venta {venta.folio}',
            referencia_tipo='venta',
            referencia_id=venta.id,
            permitir_negativo=permitir_negativo,
        )


def _obtener_turno_activo_usuario(sucursal, usuario, turno_requerido: bool = True):
    turno = TurnoCaja.objects.filter(
        sucursal=sucursal,
        usuario=usuario,
        estado=TurnoCaja.Estado.ABIERTO,
    ).first()
    if turno_requerido and not turno:
        raise ValidationError(
            {'turno': 'Debes abrir un turno de caja antes de cobrar una venta.'}
        )
    return turno


@transaction.atomic
def crear_venta(
    *,
    sucursal,
    cajero,
    detalles_data: list[dict],
    pagos_data: list[dict] | None = None,
    cliente: Cliente | None = None,
    en_espera: bool = False,
    etiqueta_espera: str = '',
    notas: str = '',
    client_uuid=None,
    creada_offline: bool = False,
    fecha_venta_cliente=None,
) -> tuple[Venta, bool]:
    """
    Crea una venta (completada o en_espera).
    Retorna `(venta, creada)` para soportar idempotencia offline por `client_uuid`.
    """
    if client_uuid is not None:
        existente = (
            Venta.objects.select_related('cliente', 'cajero', 'turno')
            .prefetch_related('detalles', 'pagos')
            .filter(client_uuid=client_uuid)
            .first()
        )
        if existente:
            return existente, False

    if cliente and cliente.tenant_id != sucursal.tenant_id:
        raise ValidationError({'cliente': 'El cliente no pertenece a tu negocio.'})

    turno = _obtener_turno_activo_usuario(
        sucursal,
        cajero,
        turno_requerido=(not en_espera and not creada_offline),
    )

    detalles, totales = _calcular_detalles_y_totales(
        sucursal,
        detalles_data,
        permitir_precio_custom=creada_offline,
    )

    folio = generar_folio_venta(sucursal)
    estado = Venta.Estado.EN_ESPERA if en_espera else Venta.Estado.COMPLETADA
    ahora = timezone.now()

    kwargs = {
        'tenant': sucursal.tenant,
        'sucursal': sucursal,
        'folio': folio,
        'turno': turno,
        'cajero': cajero,
        'cliente': cliente,
        'estado': estado,
        'etiqueta_espera': (etiqueta_espera or '').strip(),
        'notas': (notas or '').strip(),
        'creada_offline': creada_offline,
        'fecha_venta_cliente': fecha_venta_cliente or ahora,
        'completada_en': None if en_espera else ahora,
        **totales,
    }
    if client_uuid is not None:
        kwargs['client_uuid'] = client_uuid

    venta = Venta.objects.create(**kwargs)

    for det in detalles:
        det.venta = venta
    DetalleVenta.objects.bulk_create(detalles)

    if not en_espera:
        total_pagos, cambio_total, credito_total = _validar_y_aplicar_pagos(
            venta=venta,
            pagos_data=pagos_data or [],
            cliente=cliente,
        )
        _descontar_inventario_venta(
            venta,
            detalles,
            usuario=cajero,
            permitir_negativo=creada_offline,
        )
        venta.monto_pagado = total_pagos
        venta.cambio_entregado = cambio_total
        venta.saldo_credito = credito_total
        venta.save(update_fields=['monto_pagado', 'cambio_entregado', 'saldo_credito', 'actualizado_en'])

    return venta, True


@transaction.atomic
def actualizar_venta_en_espera(
    *,
    venta: Venta,
    detalles_data: list[dict],
    cliente: Cliente | None = None,
    etiqueta_espera: str | None = None,
    notas: str | None = None,
) -> Venta:
    venta_locked = Venta.objects.select_for_update().select_related('sucursal').get(pk=venta.pk)
    if venta_locked.estado != Venta.Estado.EN_ESPERA:
        raise ValidationError(
            {'estado': 'Solo se pueden modificar tickets que estén en espera.'}
        )

    if cliente and cliente.tenant_id != venta_locked.tenant_id:
        raise ValidationError({'cliente': 'El cliente no pertenece a tu negocio.'})

    detalles, totales = _calcular_detalles_y_totales(venta_locked.sucursal, detalles_data)
    venta_locked.detalles.all().delete()
    for det in detalles:
        det.venta = venta_locked
    DetalleVenta.objects.bulk_create(detalles)

    for k, v in totales.items():
        setattr(venta_locked, k, v)
    if cliente is not None:
        venta_locked.cliente = cliente
    if etiqueta_espera is not None:
        venta_locked.etiqueta_espera = etiqueta_espera.strip()
    if notas is not None:
        venta_locked.notas = notas.strip()
    venta_locked.save()
    return venta_locked


@transaction.atomic
def cobrar_venta_en_espera(
    *,
    venta: Venta,
    cajero,
    pagos_data: list[dict],
    cliente: Cliente | None = None,
) -> Venta:
    """Convierte un ticket aparcado (en_espera) en venta completada."""
    venta_locked = (
        Venta.objects.select_for_update()
        .select_related('sucursal', 'cliente')
        .prefetch_related('detalles__variante__producto')
        .get(pk=venta.pk)
    )
    if venta_locked.estado != Venta.Estado.EN_ESPERA:
        raise ValidationError({'estado': 'Este ticket ya no está en espera.'})

    turno = _obtener_turno_activo_usuario(venta_locked.sucursal, cajero, turno_requerido=True)
    cliente_final = cliente if cliente is not None else venta_locked.cliente
    if cliente_final and cliente_final.tenant_id != venta_locked.tenant_id:
        raise ValidationError({'cliente': 'El cliente no pertenece a tu negocio.'})

    detalles = list(venta_locked.detalles.all())
    if not detalles:
        raise ValidationError({'detalles': 'El ticket en espera no tiene productos.'})

    total_pagos, cambio_total, credito_total = _validar_y_aplicar_pagos(
        venta=venta_locked,
        pagos_data=pagos_data,
        cliente=cliente_final,
    )
    _descontar_inventario_venta(venta_locked, detalles, usuario=cajero)

    venta_locked.turno = turno
    venta_locked.cajero = cajero
    venta_locked.cliente = cliente_final
    venta_locked.estado = Venta.Estado.COMPLETADA
    venta_locked.monto_pagado = total_pagos
    venta_locked.cambio_entregado = cambio_total
    venta_locked.saldo_credito = credito_total
    venta_locked.completada_en = timezone.now()
    venta_locked.save()
    return venta_locked


@transaction.atomic
def descartar_venta_en_espera(venta: Venta, usuario, motivo: str = 'Ticket en espera descartado') -> Venta:
    venta_locked = Venta.objects.select_for_update().get(pk=venta.pk)
    if venta_locked.estado != Venta.Estado.EN_ESPERA:
        raise ValidationError({'estado': 'Solo se pueden descartar tickets en espera.'})

    venta_locked.estado = Venta.Estado.CANCELADA
    venta_locked.cancelada_en = timezone.now()
    venta_locked.cancelada_por = usuario
    venta_locked.motivo_cancelacion = (motivo or 'Ticket en espera descartado').strip()
    venta_locked.save(
        update_fields=[
            'estado',
            'cancelada_en',
            'cancelada_por',
            'motivo_cancelacion',
            'actualizado_en',
        ]
    )
    return venta_locked


@transaction.atomic
def cancelar_venta_completada(
    *,
    venta: Venta,
    usuario,
    supervisor,
    motivo: str,
    reingresar_inventario: bool = True,
) -> Venta:
    """
    Cancela una venta completada (nunca DELETE físico):
    - Exige motivo y supervisor autorizado.
    - Reingresa el stock vía Kardex si `reingresar_inventario=True`.
    - Revierte saldo pendiente del cliente si tuvo pago a crédito.
    - Acumula reembolso en efectivo al turno abierto si fue pagada en efectivo.
    """
    if not (motivo or '').strip():
        raise ValidationError({'motivo': 'El motivo de cancelación es obligatorio.'})

    venta_locked = (
        Venta.objects.select_for_update()
        .select_related('sucursal', 'cliente', 'turno')
        .prefetch_related('detalles__variante__producto', 'pagos')
        .get(pk=venta.pk)
    )
    if venta_locked.estado != Venta.Estado.COMPLETADA:
        raise ValidationError(
            {'estado': f'Solo se pueden cancelar ventas completadas (actual: {venta_locked.estado}).'}
        )

    if reingresar_inventario:
        for det in venta_locked.detalles.all():
            if det.variante.producto.es_servicio:
                continue
            registrar_movimiento_kardex(
                sucursal=venta_locked.sucursal,
                variante=det.variante,
                tipo=MovimientoKardex.Tipo.DEVOLUCION,
                cantidad=det.cantidad,
                usuario=usuario,
                costo_unitario=det.costo_unitario,
                motivo=f'Cancelación de venta {venta_locked.folio}: {motivo.strip()}',
                referencia_tipo='venta_cancelacion',
                referencia_id=venta_locked.id,
            )

    if venta_locked.saldo_credito > Decimal('0.00') and venta_locked.cliente_id:
        cliente_locked = Cliente.objects.select_for_update().get(pk=venta_locked.cliente_id)
        cliente_locked.saldo_pendiente = max(
            Decimal('0.00'),
            _q2(cliente_locked.saldo_pendiente - venta_locked.saldo_credito),
        )
        cliente_locked.save(update_fields=['saldo_pendiente', 'actualizado_en'])

    # Si hubo pagos en efectivo, reflejar el reembolso en el turno activo del usuario (o de la venta si sigue abierto)
    reembolso_efectivo = sum(
        (p.monto for p in venta_locked.pagos.all() if p.metodo == PagoVenta.Metodo.EFECTIVO),
        Decimal('0.00'),
    )
    if reembolso_efectivo > Decimal('0.00'):
        turno_objetivo = None
        if venta_locked.turno_id and venta_locked.turno.estado == TurnoCaja.Estado.ABIERTO:
            turno_objetivo = TurnoCaja.objects.select_for_update().get(pk=venta_locked.turno_id)
        else:
            turno_objetivo = TurnoCaja.objects.select_for_update().filter(
                sucursal=venta_locked.sucursal,
                usuario=usuario,
                estado=TurnoCaja.Estado.ABIERTO,
            ).first()
        if turno_objetivo:
            turno_objetivo.total_reembolsos_efectivo = _q2(
                turno_objetivo.total_reembolsos_efectivo + reembolso_efectivo
            )
            turno_objetivo.save(update_fields=['total_reembolsos_efectivo', 'actualizado_en'])

    venta_locked.estado = Venta.Estado.CANCELADA
    venta_locked.cancelada_en = timezone.now()
    venta_locked.cancelada_por = usuario
    venta_locked.autorizada_cancelacion_por = supervisor
    venta_locked.motivo_cancelacion = motivo.strip()
    venta_locked.save(
        update_fields=[
            'estado',
            'cancelada_en',
            'cancelada_por',
            'autorizada_cancelacion_por',
            'motivo_cancelacion',
            'actualizado_en',
        ]
    )
    return venta_locked


def generar_folio_devolucion(sucursal) -> str:
    ultima = (
        Devolucion.objects.select_for_update()
        .filter(sucursal=sucursal)
        .order_by('-id')
        .first()
    )
    siguiente = 1
    if ultima and ultima.folio.startswith('DEV-'):
        try:
            siguiente = int(ultima.folio.split('-')[-1]) + 1
        except ValueError:
            siguiente = Devolucion.objects.filter(sucursal=sucursal).count() + 1
    return f'DEV-{siguiente:06d}'


@transaction.atomic
def registrar_devolucion(
    *,
    venta: Venta,
    usuario,
    supervisor,
    detalles_data: list[dict],
    motivo: str,
    resolucion: str,
    notas: str = '',
    client_uuid=None,
) -> tuple[Devolucion, bool]:
    """
    Procesa una devolución parcial o total:
    - Exige supervisor autorizado y motivo obligatorio.
    - Reingresa automáticamente al inventario vía Kardex si estado_producto == 'buen_estado'.
    - Aplica resolución financiera: reembolso_efectivo, nota_credito (saldo_a_favor) o ajuste_credito.
    - Actualiza el estado de la venta a devuelta_parcial o devuelta.
    """
    if client_uuid is not None:
        existente = (
            Devolucion.objects.select_related('venta', 'usuario', 'autorizado_por')
            .prefetch_related('detalles')
            .filter(client_uuid=client_uuid)
            .first()
        )
        if existente:
            return existente, False

    if not (motivo or '').strip():
        raise ValidationError({'motivo': 'El motivo de la devolución es obligatorio.'})

    if not detalles_data:
        raise ValidationError({'detalles': 'Debes indicar al menos un producto a devolver.'})

    venta_locked = (
        Venta.objects.select_for_update()
        .select_related('sucursal', 'cliente', 'turno')
        .prefetch_related('detalles__variante__producto')
        .get(pk=venta.pk)
    )
    if venta_locked.estado not in (Venta.Estado.COMPLETADA, Venta.Estado.DEVUELTA_PARCIAL):
        raise ValidationError(
            {'venta': f'No se pueden devolver artículos de una venta en estado "{venta_locked.estado}".'}
        )

    detalles_venta_map = {d.id: d for d in venta_locked.detalles.all()}
    devueltas_previas = {
        row['detalle_venta_id']: row['total'] or Decimal('0.000')
        for row in DetalleDevolucion.objects.filter(detalle_venta__venta=venta_locked)
        .values('detalle_venta_id')
        .annotate(total=Sum('cantidad'))
    }

    total_devuelto = Decimal('0.00')
    lineas_nuevas = []
    acumulado_en_esta_peticion: dict[int, Decimal] = {}

    for item in detalles_data:
        det_venta: DetalleVenta = item['detalle_venta']
        if det_venta.id not in detalles_venta_map:
            raise ValidationError(
                {'detalles': f'El detalle de venta #{det_venta.id} no pertenece a la venta {venta_locked.folio}.'}
            )
        det_real = detalles_venta_map[det_venta.id]
        cantidad = item['cantidad']
        if cantidad <= Decimal('0'):
            raise ValidationError({'detalles': 'La cantidad a devolver debe ser mayor a cero.'})

        ya_devuelta = devueltas_previas.get(det_real.id, Decimal('0.000')) + acumulado_en_esta_peticion.get(
            det_real.id, Decimal('0.000')
        )
        disponible = det_real.cantidad - ya_devuelta
        if cantidad > disponible:
            raise ValidationError(
                {
                    'detalles': (
                        f'Cantidad a devolver ({cantidad}) excede lo disponible ({disponible}) '
                        f'para {det_real.nombre_producto_snapshot}.'
                    )
                }
            )
        acumulado_en_esta_peticion[det_real.id] = (
            acumulado_en_esta_peticion.get(det_real.id, Decimal('0.000')) + cantidad
        )

        # Monto proporcional al total_linea congelado (respetando descuentos e impuestos de la venta)
        monto_linea = _q2((det_real.total_linea / det_real.cantidad) * cantidad)
        total_devuelto += monto_linea

        lineas_nuevas.append(
            {
                'detalle_venta': det_real,
                'variante': det_real.variante,
                'cantidad': cantidad,
                'monto_linea': monto_linea,
                'estado_producto': item.get(
                    'estado_producto', DetalleDevolucion.EstadoProducto.BUEN_ESTADO
                ),
            }
        )

    # Validar resolución financiera antes de crear registros
    turno_activo = TurnoCaja.objects.filter(
        sucursal=venta_locked.sucursal,
        usuario=usuario,
        estado=TurnoCaja.Estado.ABIERTO,
    ).first()

    if resolucion == Devolucion.Resolucion.NOTA_CREDITO:
        if not venta_locked.cliente_id:
            raise ValidationError(
                {'resolucion': 'Para generar una nota de crédito la venta debe estar vinculada a un cliente.'}
            )
    elif resolucion == Devolucion.Resolucion.AJUSTE_CREDITO:
        if not venta_locked.cliente_id:
            raise ValidationError(
                {'resolucion': 'Para ajustar crédito la venta debe estar vinculada a un cliente.'}
            )
        cliente_check = Cliente.objects.select_for_update().get(pk=venta_locked.cliente_id)
        if cliente_check.saldo_pendiente < total_devuelto:
            raise ValidationError(
                {
                    'resolucion': (
                        f'El saldo pendiente del cliente (${cliente_check.saldo_pendiente}) es menor '
                        f'al total devuelto (${total_devuelto}). Usa nota_credito o reembolso_efectivo.'
                    )
                }
            )

    folio = generar_folio_devolucion(venta_locked.sucursal)
    kwargs = {
        'tenant': venta_locked.tenant,
        'sucursal': venta_locked.sucursal,
        'folio': folio,
        'venta': venta_locked,
        'turno': turno_activo,
        'usuario': usuario,
        'autorizado_por': supervisor,
        'motivo': motivo.strip(),
        'resolucion': resolucion,
        'total_devuelto': total_devuelto,
        'notas': (notas or '').strip(),
    }
    if client_uuid is not None:
        kwargs['client_uuid'] = client_uuid

    devolucion = Devolucion.objects.create(**kwargs)

    detalles_objs = []
    for ln in lineas_nuevas:
        detalles_objs.append(
            DetalleDevolucion(
                devolucion=devolucion,
                detalle_venta=ln['detalle_venta'],
                variante=ln['variante'],
                cantidad=ln['cantidad'],
                monto_linea=ln['monto_linea'],
                estado_producto=ln['estado_producto'],
            )
        )
        # Reingreso automático al inventario solo si está en buen estado y no es servicio
        if (
            ln['estado_producto'] == DetalleDevolucion.EstadoProducto.BUEN_ESTADO
            and not ln['variante'].producto.es_servicio
        ):
            registrar_movimiento_kardex(
                sucursal=venta_locked.sucursal,
                variante=ln['variante'],
                tipo=MovimientoKardex.Tipo.DEVOLUCION,
                cantidad=ln['cantidad'],
                usuario=usuario,
                costo_unitario=ln['detalle_venta'].costo_unitario,
                motivo=f'Devolución {folio} (venta {venta_locked.folio}): {motivo.strip()}',
                referencia_tipo='devolucion',
                referencia_id=devolucion.id,
            )

    DetalleDevolucion.objects.bulk_create(detalles_objs)

    # Aplicar resolución financiera
    if resolucion == Devolucion.Resolucion.REEMBOLSO_EFECTIVO and turno_activo:
        turno_locked = TurnoCaja.objects.select_for_update().get(pk=turno_activo.pk)
        turno_locked.total_reembolsos_efectivo = _q2(
            turno_locked.total_reembolsos_efectivo + total_devuelto
        )
        turno_locked.save(update_fields=['total_reembolsos_efectivo', 'actualizado_en'])
    elif resolucion == Devolucion.Resolucion.NOTA_CREDITO:
        cliente_locked = Cliente.objects.select_for_update().get(pk=venta_locked.cliente_id)
        cliente_locked.saldo_a_favor = _q2(cliente_locked.saldo_a_favor + total_devuelto)
        cliente_locked.save(update_fields=['saldo_a_favor', 'actualizado_en'])
    elif resolucion == Devolucion.Resolucion.AJUSTE_CREDITO:
        cliente_locked = Cliente.objects.select_for_update().get(pk=venta_locked.cliente_id)
        cliente_locked.saldo_pendiente = _q2(cliente_locked.saldo_pendiente - total_devuelto)
        cliente_locked.save(update_fields=['saldo_pendiente', 'actualizado_en'])

    # Determinar si la venta quedó devuelta totalmente o parcialmente
    devolucion_total = True
    for det_id, det_v in detalles_venta_map.items():
        total_dev_linea = devueltas_previas.get(det_id, Decimal('0.000')) + acumulado_en_esta_peticion.get(
            det_id, Decimal('0.000')
        )
        if total_dev_linea < det_v.cantidad:
            devolucion_total = False
            break

    venta_locked.estado = Venta.Estado.DEVUELTA if devolucion_total else Venta.Estado.DEVUELTA_PARCIAL
    venta_locked.save(update_fields=['estado', 'actualizado_en'])

    return devolucion, True

