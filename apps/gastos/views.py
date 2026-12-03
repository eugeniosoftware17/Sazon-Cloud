"""Compras y gastos: todo el dinero que sale. La comida que se compra para cocinar no lleva inventario."""

from django.contrib import messages
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.usuarios.permisos import requiere

from .forms import GastoForm
from .models import Gasto

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']


def _mes(request):
    texto = request.GET.get('mes') or request.POST.get('mes') or ''
    hoy = timezone.localdate()
    try:
        anio, mes = (int(x) for x in texto.split('-'))
        if not 1 <= mes <= 12 or anio < 2000:
            raise ValueError
    except ValueError:
        anio, mes = hoy.year, hoy.month
    return anio, mes


def _pagina(request, form=None, gasto=None, modo='', status=200):
    anio, mes = _mes(request)
    lista = Gasto.objects.filter(fecha__year=anio, fecha__month=mes).select_related('usuario')
    total = lista.aggregate(s=Sum('monto'))['s'] or 0
    comida = lista.filter(categoria=Gasto.Categoria.COMIDA).aggregate(s=Sum('monto'))['s'] or 0
    # lo que más se anota, para no escribirlo de nuevo
    conceptos = []
    if modo:
        conceptos = [c['concepto'] for c in Gasto.objects.order_by().values('concepto').annotate(n=Count('pk')).order_by('-n')[:40]]
    return render(request, 'gastos/inicio.html', {
        'gastos': lista, 'total': total, 'comida': comida, 'otros': total - comida,
        'mes': f'{anio}-{mes:02d}', 'mes_texto': f'{MESES[mes - 1]} {anio}',
        'form': form, 'gasto': gasto, 'modo': modo, 'conceptos': conceptos,
    }, status=status)


def _volver_al_mes(fecha):
    return redirect(f"{reverse('gastos:inicio')}?mes={fecha:%Y-%m}")


@requiere('gastos')
def inicio(request):
    return _pagina(request)


@requiere('gastos', 'editar')
def nuevo(request):
    form = GastoForm(request.POST or None, initial={'fecha': timezone.localdate()})
    if request.method == 'POST':
        if form.is_valid():
            gasto = form.save(commit=False)
            gasto.usuario = request.user
            gasto.save()
            messages.success(request, 'Anotado')
            return _volver_al_mes(gasto.fecha)
        return _pagina(request, form=form, modo='nuevo', status=400)
    return _pagina(request, form=form, modo='nuevo')


@requiere('gastos', 'editar')
def editar(request, pk):
    gasto = get_object_or_404(Gasto, pk=pk)
    form = GastoForm(request.POST or None, instance=gasto)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Cambios guardados')
            return _volver_al_mes(gasto.fecha)
        return _pagina(request, form=form, gasto=gasto, modo='editar', status=400)
    return _pagina(request, form=form, gasto=gasto, modo='editar')


@requiere('gastos', 'editar')
def eliminar(request, pk):
    gasto = get_object_or_404(Gasto, pk=pk)
    if request.method == 'POST':
        fecha = gasto.fecha
        gasto.delete()
        messages.success(request, 'Eliminado')
        return _volver_al_mes(fecha)
    return _pagina(request, gasto=gasto, modo='eliminar')
