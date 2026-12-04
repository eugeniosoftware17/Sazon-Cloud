import base64
import io
import json
import tempfile
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from . import catalogo
from .models import Categoria, Producto

FOTO = 'https://fotos.ejemplo.com/productos/rones/P1.webp?v=1'
RESPUESTA = {'results': [
    {'codigo': 'P1', 'nombre': 'BRUGAL AÑEJO', 'categoria': 'rones', 'grupo': 'bebidas', 'marca': '', 'modelo': '', 'foto_url': FOTO},
    {'codigo': 'P2', 'nombre': 'SIN FOTO', 'categoria': 'otra', 'grupo': None, 'marca': '', 'modelo': '', 'foto_url': None}]}


@override_settings(CATALOGO_URL='https://catalogo.ejemplo.com', CATALOGO_API_KEY='clave-de-prueba')
class CatalogoTests(TestCase):
    def setUp(self):
        carpeta = self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))
        self.enterContext(self.settings(MEDIA_ROOT=carpeta))
        self.client.force_login(User.objects.create_superuser('jefa'))
        self.bebidas = Categoria.objects.get(nombre='Bebidas')

    def buscar(self, **respuesta):
        with patch('apps.productos.catalogo.urlopen', **respuesta) as self.pedido:
            return self.client.get(reverse('productos:catalogo'), {'q': 'brugal'}).json()

    def encontrados(self):
        return self.buscar(return_value=io.BytesIO(json.dumps(RESPUESTA).encode()))['productos']

    def guardar(self, producto=None, **extra):
        url = reverse('productos:editar', args=[producto.pk]) if producto else reverse('productos:nuevo')
        r = self.client.post(url, {'nombre': 'Brugal', 'categoria': self.bebidas.pk, 'precio': '450', 'activo': 'on'} | extra)
        self.assertEqual(r.status_code, 302)
        return Producto.objects.get(nombre='Brugal')

    def test_busca_con_la_clave_y_propone_la_categoria(self):
        ron, otro = self.encontrados()
        self.assertEqual(self.pedido.call_args[0][0].get_header('X-api-key'), 'clave-de-prueba')
        self.assertEqual((ron['nombre'], ron['foto'], ron['categoria']), ('BRUGAL AÑEJO', FOTO, self.bebidas.pk))
        self.assertEqual((otro['elegido'], otro['categoria']), ('', None))

    def test_elegir_y_quitar_la_foto(self):
        p = self.guardar(catalogo=self.encontrados()[0]['elegido'])
        self.assertEqual(p.foto_url, FOTO)
        self.assertContains(self.client.get(reverse('productos:inicio')), FOTO)
        self.assertEqual(self.guardar(p).foto_url, FOTO)  # guardar otra cosa no la quita
        self.assertEqual(self.guardar(p, quitar_catalogo='on').foto_url, '')

    def test_no_acepta_una_direccion_inventada(self):
        self.assertEqual(self.guardar(catalogo='https://otro.com/x.png').foto_url, '')

    def test_si_el_catalogo_falla_se_avisa_y_se_puede_crear(self):
        for error in (URLError('sin internet'), TimeoutError(), HTTPError('', 500, '', {}, None)):
            self.assertIn('no está disponible', self.buscar(side_effect=error)['error'])
        self.assertIn('clave', self.buscar(side_effect=HTTPError('', 401, '', {}, None))['error'])
        self.guardar()

    def test_sin_configurar_no_aparece(self):
        self.assertContains(self.client.get(reverse('productos:nuevo')), 'id="catalogo"')
        with override_settings(CATALOGO_API_KEY=''):
            self.assertNotContains(self.client.get(reverse('productos:nuevo')), 'id="catalogo"')
            self.assertEqual(self.buscar()['productos'], [])
            self.pedido.assert_not_called()

    def foto_propia(self):
        archivo = io.BytesIO()
        Image.new('RGB', (1600, 900), 'red').save(archivo, 'JPEG')
        return SimpleUploadedFile('foto.jpg', archivo.getvalue(), 'image/jpeg')

    def enviar(self, **respuesta):
        with patch('apps.productos.catalogo.urlopen', **respuesta) as pedido:
            catalogo.enviar_fotos()
        return pedido

    def test_una_foto_propia_se_avisa_una_vez(self):
        with patch('apps.productos.catalogo.threading.Thread') as hilo, self.captureOnCommitCallbacks(execute=True):
            p = self.guardar(foto=self.foto_propia())
        hilo.assert_called_once()
        # Sin internet o con el catálogo caído queda pendiente
        for error in (URLError('sin internet'), HTTPError('', 500, '', {}, None)):
            self.enviar(side_effect=error)
            p.refresh_from_db()
            self.assertTrue(p.foto_por_avisar)
        pedido = self.enviar().call_args[0][0]
        datos = json.loads(pedido.data)
        self.assertEqual((pedido.get_header('X-api-key'), datos['nombre'], datos['categoria']), ('clave-de-prueba', 'Brugal', 'bebidas'))
        self.assertEqual(Image.open(io.BytesIO(base64.b64decode(datos['foto']))).size, (800, 450))
        self.guardar(p)
        self.enviar().assert_not_called()

    def test_no_se_avisa_la_foto_del_catalogo_ni_sin_configurar(self):
        p = self.guardar(catalogo=self.encontrados()[0]['elegido'])
        self.assertFalse(p.foto_por_avisar)
        with override_settings(CATALOGO_API_KEY=''):
            self.assertFalse(self.guardar(p, foto=self.foto_propia()).foto_por_avisar)
