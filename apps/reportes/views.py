from datetime import date, timedelta

from django.shortcuts import render
from django.utils import timezone

from apps.usuarios.permisos import requiere

from . import calculos


@requiere('reportes')
def inicio(request):
    rango = request.GET.get('rango', '7')
    gran = request.GET.get('gran', 'dia')
    if rango not in dict(calculos.RANGOS):
        rango = '7'
    if gran not in dict(calculos.GRANOS):
        gran = 'dia'
    return render(request, 'reportes/estadisticas.html', {
        'seccion': 'estadisticas', 'e': calculos.estadisticas(rango, gran),
        'rango': rango, 'gran': gran, 'rangos': calculos.RANGOS, 'granos': calculos.GRANOS,
    })


@requiere('reportes')
def ganancias(request):
    """Lo que quedó en la semana o el mes."""
    ver = 'mes' if request.GET.get('ver') == 'mes' else 'semana'
    hoy = timezone.localdate()
    try:
        dia = min(date.fromisoformat(request.GET.get('dia', '')), hoy)
        if dia.year < 2000:
            raise ValueError
    except ValueError:
        dia = hoy
    desde, hasta = calculos.periodo(ver, dia)
    return render(request, 'reportes/ganancias.html', {
        'seccion': 'ganancias', 'g': calculos.ganancias(desde, hasta), 'ver': ver, 'desde': desde, 'hasta': hasta,
        'anterior': desde - timedelta(days=1), 'siguiente': hasta + timedelta(days=1) if hasta < hoy else None,
    })
