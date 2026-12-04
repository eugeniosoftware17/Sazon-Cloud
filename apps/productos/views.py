from django.contrib import messages
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.usuarios.permisos import puede, requiere

from . import catalogo
from .forms import ProductoForm
from .models import Categoria, Producto

ESTADOS = [('', 'Todos'), ('activo', 'Activos'), ('inactivo', 'Desactivados'), ('bajo', 'Poco stock o agotados')]


def _filtrar(request):
    q = request.GET.get('q', '').strip()
    cat = request.GET.get('cat', '')
    estado = request.GET.get('estado', '')
    lista = Producto.objects.select_related('categoria').prefetch_related('componentes__producto')
    if q:
        lista = lista.filter(nombre__icontains=q)
    if cat.isdigit():
        lista = lista.filter(categoria_id=cat)
    if estado == 'activo':
        lista = lista.filter(activo=True)
    elif estado == 'inactivo':
        lista = lista.filter(activo=False)
    elif estado == 'bajo':
        lista = lista.filter(controla_stock=True).filter(Q(stock__lte=0) | Q(stock__lte=F('stock_minimo')))
    filtros = {'q': q, 'cat': cat, 'estado': estado}
    return lista, filtros


def _pagina(request, form=None, producto=None, status=200, eliminar=False, motivo=''):
    lista, filtros = _filtrar(request)
    return render(request, 'productos/inicio.html', {
        'productos': lista,
        'categorias': Categoria.objects.all(),
        'estados': ESTADOS,
        'filtros': filtros,
        'hay_filtros': any(filtros.values()),
        'hay_productos': Producto.objects.exists(),
        'form': form,
        'costos': {p.pk: float(p.costo) for p in Producto.objects.filter(es_combo=False)} if form else {},
        'producto': producto,
        'eliminar': eliminar,
        'motivo': motivo,
        'volver': _destino(request),
        'usa_catalogo': catalogo.disponible(),
        'admin': puede(request.user, 'productos', 'editar'),
    }, status=status)


def _destino(request):
    """Filtros de la lista a los que se vuelve (solo se acepta una query string, nunca otra dirección)."""
    destino = request.POST.get('volver') or request.GET.get('volver') or ''
    return destino if destino.startswith('?') else ''


def _volver(request):
    return redirect(reverse('productos:inicio') + _destino(request))


@requiere('productos')
def inicio(request):
    return _pagina(request)


@requiere('productos', 'editar')
def buscar_catalogo(request):
    """Sugerencias con foto mientras se escribe el nombre del producto."""
    texto = request.GET.get('q', '').strip()[:60]
    if len(texto) < 2 or not catalogo.disponible():
        return JsonResponse({'productos': []})
    try:
        return JsonResponse({'productos': catalogo.buscar(texto, Categoria.objects.all())})
    except catalogo.CatalogoError as error:
        return JsonResponse({'productos': [], 'error': str(error)})


@requiere('productos', 'editar')
def nuevo(request):
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                form.save(usuario=request.user)
            messages.success(request, 'Producto creado')
            return _volver(request)
        return _pagina(request, form=form, status=400)
    return _pagina(request, form=ProductoForm())


@requiere('productos', 'editar')
def editar(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES, instance=producto)
        if form.is_valid():
            form.save()
            messages.success(request, 'Cambios guardados')
            return _volver(request)
        return _pagina(request, form=form, producto=producto, status=400)
    return _pagina(request, form=ProductoForm(instance=producto), producto=producto)


@requiere('productos', 'editar')
def eliminar(request, pk):
    """Elimina un producto creado por error. Si ya se vendió (o está en una mesa o en un combo) no se puede: se desactiva."""
    from apps.inventario.models import Movimiento

    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        with transaction.atomic():
            producto = get_object_or_404(Producto.objects.select_for_update(), pk=pk)
            motivo = producto.motivo_no_eliminar()
            if not motivo:
                nombre = producto.nombre
                # sin ventas, sus movimientos solo pueden ser entradas o ajustes de este producto equivocado
                Movimiento.objects.filter(producto=producto).delete()
                foto = producto.foto.name if producto.foto else ''
                producto.delete()
        if motivo:
            return _pagina(request, producto=producto, eliminar=True, motivo=motivo, status=400)
        if foto:
            transaction.on_commit(lambda: Producto._meta.get_field('foto').storage.delete(foto))
        messages.success(request, f'Producto {nombre} eliminado')
        return _volver(request)
    return _pagina(request, producto=producto, eliminar=True, motivo=producto.motivo_no_eliminar())


@require_POST
@requiere('venta_directa', 'editar')
def agotado(request, pk):
    """Desde la pantalla de vender: el plato se acabó por hoy (o volvió a haber). Mañana vuelve solo."""
    producto = get_object_or_404(Producto, pk=pk)
    if not producto.es_plato:
        return JsonResponse({'ok': False, 'error': f'{producto.nombre} no es un plato: se agota solo según el inventario.'}, status=400)
    producto.agotado_el = None if producto.agotado_hoy else timezone.localdate()
    producto.save(update_fields=['agotado_el', 'actualizado'])
    # se devuelven todos porque un combo también se agota con su plato
    activos = Producto.objects.filter(activo=True).prefetch_related('componentes__producto')
    return JsonResponse({'ok': True, 'agotado': producto.agotado_hoy, 'stock': {p.pk: p.stock_js for p in activos}})
