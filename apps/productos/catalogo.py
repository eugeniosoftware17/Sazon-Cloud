"""Catálogo de Productos de Cloud Tech System: nombres y fotos ya listos para usar.

Es opcional. Si no está configurado o no responde, los productos se crean como siempre.
"""
import base64
import io
import json
import logging
import threading
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core import signing
from django.db import connection
from django.utils.text import slugify
from PIL import Image, ImageOps

log = logging.getLogger(__name__)
SAL = 'catalogo-foto'


class CatalogoError(Exception):
    """El mensaje se le muestra al usuario."""


def disponible():
    return bool(settings.CATALOGO_URL and settings.CATALOGO_API_KEY)


def normalizar(texto):
    texto = unicodedata.normalize('NFD', texto or '')
    return ''.join(c for c in texto if not unicodedata.combining(c)).lower().strip()


def buscar(texto, categorias):
    """Productos del catálogo con ese nombre. `categorias` son las del negocio, para proponer la que corresponde."""
    pedido = Request(
        f'{settings.CATALOGO_URL}/api/productos/?' + urlencode({'buscar': texto, 'por_pagina': 8}),
        headers={'X-API-Key': settings.CATALOGO_API_KEY, 'Accept': 'application/json', 'User-Agent': 'SazonCloud'})
    try:
        with urlopen(pedido, timeout=5) as respuesta:
            encontrados = json.load(respuesta)['results']
    except HTTPError as error:
        log.warning('El catálogo respondió %s', error.code)
        if error.code in (401, 403):
            raise CatalogoError('La clave del catálogo no es válida.')
        raise CatalogoError('El catálogo no está disponible ahora.')
    except (OSError, ValueError, KeyError) as error:
        log.warning('No se pudo consultar el catálogo: %s', error)
        raise CatalogoError('El catálogo no está disponible ahora.')

    por_nombre = {normalizar(c.nombre): c.pk for c in categorias}
    return [{
        'nombre': p['nombre'][:40],
        'foto': p['foto_url'] or '',
        'categoria': por_nombre.get(p['categoria']) or por_nombre.get(p.get('grupo')),
        # Firmada: al guardar solo se acepta una foto que de verdad salió del catálogo
        'elegido': signing.dumps(p['foto_url'], salt=SAL) if p['foto_url'] else '',
    } for p in encontrados]


def foto_elegida(firma):
    """La dirección de la foto que se eligió, o '' si no se eligió ninguna."""
    try:
        return signing.loads(firma, salt=SAL, max_age=86400) if firma else ''
    except signing.BadSignature:
        return ''


def avisar_fotos():
    """Manda las fotos propias a Cloud Tech System sin hacer esperar a quien guardó el producto."""
    from .models import Producto
    if disponible() and Producto.objects.filter(foto_por_avisar=True).exists():
        threading.Thread(target=_avisar_en_segundo_plano, daemon=True).start()


def _avisar_en_segundo_plano():
    try:
        enviar_fotos()
    except Exception:
        log.exception('No se pudieron mandar las fotos al catálogo')
    finally:
        connection.close()


def enviar_fotos():
    """Lo que no se pueda mandar queda pendiente y se intenta de nuevo al guardar otro producto."""
    from apps.configuracion.models import Configuracion

    from .models import Producto
    negocio = Configuracion.obtener().nombre
    for p in Producto.objects.filter(foto_por_avisar=True).select_related('categoria'):
        try:
            datos = {'nombre': p.nombre, 'negocio': negocio, 'categoria': slugify(p.categoria.nombre), 'foto': _foto_liviana(p.foto)}
        except (OSError, ValueError) as error:
            log.warning('No se pudo leer la foto de %s: %s', p, error)
        else:
            pedido = Request(
                f'{settings.CATALOGO_URL}/api/sugerencias/', data=json.dumps(datos).encode(), method='POST',
                headers={'X-API-Key': settings.CATALOGO_API_KEY, 'Content-Type': 'application/json',
                         'Accept': 'application/json', 'User-Agent': 'SazonCloud'})
            try:
                urlopen(pedido, timeout=20).close()
            except HTTPError as error:
                log.warning('El catálogo respondió %s a la foto de %s', error.code, p)
                if error.code != 400:  # 400: esa foto no sirve y no vale la pena insistir
                    return
            except OSError as error:
                log.warning('No se pudo mandar la foto de %s: %s', p, error)
                return
        # Con el nombre del archivo: si mientras tanto subieron otra foto, esa sigue pendiente
        Producto.objects.filter(pk=p.pk, foto=p.foto.name).update(foto_por_avisar=False)


def _foto_liviana(foto):
    with foto.open('rb') as archivo, Image.open(archivo) as original:
        imagen = ImageOps.exif_transpose(original).convert('RGBA')
    imagen.thumbnail((800, 800))
    salida = io.BytesIO()
    imagen.save(salida, 'WEBP', quality=90)
    return base64.b64encode(salida.getvalue()).decode()
