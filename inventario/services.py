from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from catalogo.models import InventarioSucursal, VarianteProducto
from .models import Compra, MovimientoKardex


@transaction.atomic
def registrar_movimiento_kardex(
    *,
    sucursal,
    variante: VarianteProducto,
    tipo: str,
    cantidad: Decimal,
    usuario,
    costo_unitario: Decimal | None = None,
    motivo: str = '',
    referencia_tipo: str = '',
    referencia_id: int | None = None,
    client_uuid=None,
    actualizar_costo_promedio: bool = False,
    permitir_negativo: bool = False,
) -> MovimientoKardex:
    """
    Servicio central y atómico para todo cambio de stock.
    - Garantiza idempotencia por `client_uuid` (Offline-First).
    - Bloquea `InventarioSucursal` con `select_for_update()`.
    - Recalcula costo promedio ponderado en entradas por compra.
    """
    if client_uuid is not None:
        existente = MovimientoKardex.objects.filter(client_uuid=client_uuid).first()
        if existente:
            return existente

    if cantidad <= Decimal('0'):
        raise ValidationError({'cantidad': 'La cantidad del movimiento debe ser mayor a cero.'})

    if tipo in MovimientoKardex.TIPOS_MOTIVO_OBLIGATORIO and not (motivo or '').strip():
        raise ValidationError(
            {'motivo': f'El motivo es obligatorio para movimientos de tipo "{tipo}".'}
        )

    if variante.producto.es_servicio:
        raise ValidationError(
            {'variante': 'No se registran movimientos de inventario para productos de tipo servicio.'}
        )

    if variante.tenant_id != sucursal.tenant_id:
        raise ValidationError(
            {'variante': 'La variante no pertenece al mismo negocio que la sucursal.'}
        )

    # Asegura la existencia del registro de inventario en la sucursal y lo bloquea
    inv, _ = InventarioSucursal.objects.select_for_update().get_or_create(
        tenant=sucursal.tenant,
        sucursal=sucursal,
        variante=variante,
        defaults={'stock_actual': Decimal('0.000'), 'stock_minimo': Decimal('0.000')},
    )

    es_entrada = tipo in MovimientoKardex.TIPOS_ENTRADA
    stock_anterior = inv.stock_actual
    stock_nuevo = stock_anterior + cantidad if es_entrada else stock_anterior - cantidad

    if not es_entrada and not permitir_negativo and stock_nuevo < Decimal('0.000'):
        raise ValidationError(
            {
                'cantidad': (
                    f'Stock insuficiente para {variante.nombre_completo} ({variante.sku}). '
                    f'Disponible: {stock_anterior}, solicitado: {cantidad}.'
                )
            }
        )

    costo_aplicado = (
        costo_unitario if costo_unitario is not None else variante.precio_compra
    )

    # Recálculo de costo promedio ponderado antes de sumar el nuevo stock
    if actualizar_costo_promedio and es_entrada and costo_aplicado > Decimal('0'):
        variante_locked = VarianteProducto.objects.select_for_update().get(pk=variante.pk)
        stock_total_previo = (
            InventarioSucursal.objects.filter(variante=variante_locked)
            .aggregate(total=Sum('stock_actual'))['total']
            or Decimal('0.000')
        )
        if stock_total_previo <= Decimal('0.000'):
            nuevo_costo = costo_aplicado
        else:
            valor_actual = stock_total_previo * variante_locked.precio_compra
            valor_nuevo = cantidad * costo_aplicado
            nuevo_costo = (valor_actual + valor_nuevo) / (stock_total_previo + cantidad)

        variante_locked.precio_compra = nuevo_costo.quantize(
            Decimal('0.0001'), rounding=ROUND_HALF_UP
        )
        variante_locked.save(update_fields=['precio_compra', 'actualizado_en'])

    inv.stock_actual = stock_nuevo
    inv.save(update_fields=['stock_actual', 'actualizado_en'])

    kwargs_mov = {
        'tenant': sucursal.tenant,
        'sucursal': sucursal,
        'variante': variante,
        'tipo': tipo,
        'cantidad': cantidad,
        'stock_anterior': stock_anterior,
        'stock_nuevo': stock_nuevo,
        'costo_unitario': costo_aplicado,
        'motivo': (motivo or '').strip(),
        'referencia_tipo': referencia_tipo,
        'referencia_id': referencia_id,
        'usuario': usuario,
    }
    if client_uuid is not None:
        kwargs_mov['client_uuid'] = client_uuid

    return MovimientoKardex.objects.create(**kwargs_mov)


def generar_folio_compra(sucursal) -> str:
    """Genera folio consecutivo sin huecos por sucursal (CMP-000001)."""
    ultimo = (
        Compra.objects.select_for_update()
        .filter(sucursal=sucursal)
        .order_by('-id')
        .first()
    )
    siguiente = 1
    if ultimo and ultimo.folio.startswith('CMP-'):
        try:
            siguiente = int(ultimo.folio.split('-')[-1]) + 1
        except ValueError:
            siguiente = Compra.objects.filter(sucursal=sucursal).count() + 1
    return f'CMP-{siguiente:06d}'


@transaction.atomic
def confirmar_compra(compra: Compra, usuario) -> Compra:
    """Confirma una compra en borrador: suma inventario y actualiza costo promedio ponderado."""
    compra_locked = (
        Compra.objects.select_for_update()
        .select_related('sucursal', 'proveedor')
        .prefetch_related('detalles__variante__producto')
        .get(pk=compra.pk)
    )
    if compra_locked.estado != Compra.Estado.BORRADOR:
        raise ValidationError(
            {'estado': f'Solo se pueden confirmar compras en borrador (actual: {compra_locked.estado}).'}
        )

    detalles = list(compra_locked.detalles.all())
    if not detalles:
        raise ValidationError({'detalles': 'La compra no tiene partidas para confirmar.'})

    for det in detalles:
        registrar_movimiento_kardex(
            sucursal=compra_locked.sucursal,
            variante=det.variante,
            tipo=MovimientoKardex.Tipo.COMPRA,
            cantidad=det.cantidad,
            usuario=usuario,
            costo_unitario=det.costo_unitario,
            motivo=f'Entrada por compra {compra_locked.folio}',
            referencia_tipo='compra',
            referencia_id=compra_locked.id,
            actualizar_costo_promedio=True,
        )

    compra_locked.estado = Compra.Estado.CONFIRMADA
    compra_locked.confirmada_en = timezone.now()
    compra_locked.save(update_fields=['estado', 'confirmada_en', 'actualizado_en'])
    return compra_locked


@transaction.atomic
def cancelar_compra(compra: Compra, usuario, motivo: str) -> Compra:
    """Cancela una compra (sin borrarla) y revierte el stock si ya había sido confirmada."""
    if not (motivo or '').strip():
        raise ValidationError({'motivo': 'El motivo de cancelación es obligatorio.'})

    compra_locked = (
        Compra.objects.select_for_update()
        .select_related('sucursal')
        .prefetch_related('detalles__variante__producto')
        .get(pk=compra.pk)
    )
    if compra_locked.estado == Compra.Estado.CANCELADA:
        raise ValidationError({'estado': 'La compra ya se encuentra cancelada.'})

    if compra_locked.estado == Compra.Estado.CONFIRMADA:
        for det in compra_locked.detalles.all():
            registrar_movimiento_kardex(
                sucursal=compra_locked.sucursal,
                variante=det.variante,
                tipo=MovimientoKardex.Tipo.CANCELACION_COMPRA,
                cantidad=det.cantidad,
                usuario=usuario,
                costo_unitario=det.costo_unitario,
                motivo=f'Cancelación compra {compra_locked.folio}: {motivo.strip()}',
                referencia_tipo='compra_cancelacion',
                referencia_id=compra_locked.id,
                actualizar_costo_promedio=False,
            )

    compra_locked.estado = Compra.Estado.CANCELADA
    compra_locked.cancelada_en = timezone.now()
    compra_locked.motivo_cancelacion = motivo.strip()
    compra_locked.save(
        update_fields=['estado', 'cancelada_en', 'motivo_cancelacion', 'actualizado_en']
    )
    return compra_locked
