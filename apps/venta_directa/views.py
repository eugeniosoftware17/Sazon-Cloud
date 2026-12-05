from decimal import Decimal
from types import SimpleNamespace

from django.shortcuts import render
from django.views.decorators.clickjacking import xframe_options_sameorigin

from apps.productos.models import Categoria, Producto
from apps.usuarios.permisos import requiere
from apps.ventas.servicios import VentaError, calcular, leer_precio


@requiere('venta_directa')
def inicio(request):
    categorias = list(Categoria.objects.all())
    productos = Producto.objects.filter(activo=True).select_related('categoria').prefetch_related('componentes__producto')
    return render(request, 'venta_directa/inicio.html', {
        'categorias': categorias,
        'productos': productos,
        'categoria_inicial': categorias[0].pk if categorias else None,
    })


@xframe_options_sameorigin  # se imprime desde un marco escondido en la misma página
@requiere('venta_directa')
def precuenta(request):
    """Pre-cuenta de lo que está en pantalla (?p=id:cantidad[:precio],…). Usa el mismo diseño que el recibo.
    El precio solo se toma en cuenta para la comida (es lo único a lo que se le puede cambiar)."""
    pedidos, precios = {}, {}
    for parte in request.GET.get('p', '').split(','):
        pid, cant, precio = (parte.split(':') + ['', ''])[:3]
        if pid.isdigit() and cant.isdigit() and int(cant) > 0:
            pedidos[int(pid)] = pedidos.get(int(pid), 0) + int(cant)
            try:
                if leer_precio(precio) is not None:
                    precios[int(pid)] = leer_precio(precio)
            except VentaError:
                pass
    productos = Producto.objects.filter(activo=True).in_bulk(list(pedidos))
    lineas = []
    for pid, cant in pedidos.items():
        if pid in productos:
            p = productos[pid]
            unitario = precios[pid] if pid in precios and p.es_plato else p.precio
            lineas.append(SimpleNamespace(producto=p, cantidad=cant, precio_unitario=unitario, importe=unitario * cant))
    return render(request, 'mesas/precuenta.html', {
        'cuenta': {
            'mesa': SimpleNamespace(nombre='Venta directa', mesera=None),
            'lineas': lineas,
            't': calcular(sum((l.importe for l in lineas), Decimal('0'))),
        },
        'imprimir': request.GET.get('imprimir') == '1',
    })
