"""Cambiar el precio de la comida al cobrar: solo comida, solo con permiso, y queda marcado."""
import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.configuracion.models import Configuracion
from apps.mesas.models import Consumo, Mesa
from apps.mesas.servicios import abrir, cambiar_consumo
from apps.productos.models import Categoria, Producto
from apps.usuarios.permisos import PLANTILLA_CAJA, guardar_permisos

from .cierre import resumen_dia
from .models import Venta


class PrecioComidaTests(TestCase):
    def setUp(self):
        conf = Configuracion.obtener()
        conf.cobrar_propina = conf.cobrar_itbis = False
        conf.save()
        self.con_permiso = User.objects.create_user('caja1', password='prueba-segura-123')
        guardar_permisos(self.con_permiso, {**PLANTILLA_CAJA, 'precio_comida': 'editar'})
        self.sin_permiso = User.objects.create_user('caja2', password='prueba-segura-123')
        guardar_permisos(self.sin_permiso, PLANTILLA_CAJA)
        cat = Categoria.objects.first()
        self.pollo = Producto.objects.create(nombre='Pollo guisado', categoria=cat, precio=250, controla_stock=False)
        self.refresco = Producto.objects.create(nombre='Refresco', categoria=cat, precio=60, stock=10)

    def cobrar(self, usuario, lineas):
        self.client.force_login(usuario)
        return self.client.post(reverse('ventas:cobrar'), json.dumps({'lineas': lineas, 'metodo': 'Tarjeta'}),
                                content_type='application/json')

    # ---------- Venta directa ----------
    def test_comida_a_otro_precio_se_cobra_y_queda_marcada(self):
        r = self.cobrar(self.con_permiso, [{'id': self.pollo.pk, 'cantidad': 2, 'precio': 150},
                                           {'id': self.refresco.pk, 'cantidad': 1}])
        self.assertEqual(r.status_code, 200, r.content)
        v = Venta.objects.get()
        self.assertEqual(v.subtotal, 2 * 150 + 60)
        pollo = v.lineas.get(producto=self.pollo)
        self.assertEqual((pollo.precio, pollo.precio_normal, pollo.precio_cambiado), (150, 250, True))
        self.assertFalse(v.lineas.get(producto=self.refresco).precio_cambiado)
        self.pollo.refresh_from_db()
        self.assertEqual(self.pollo.precio, 250)  # el precio normal no cambia

    def test_tambien_se_puede_subir(self):
        r = self.cobrar(self.con_permiso, [{'id': self.pollo.pk, 'cantidad': 1, 'precio': 300}])
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Venta.objects.get().subtotal, 300)

    def test_sin_permiso_no_se_puede(self):
        r = self.cobrar(self.sin_permiso, [{'id': self.pollo.pk, 'cantidad': 1, 'precio': 100}])
        self.assertEqual(r.status_code, 400)
        self.assertIn('permiso', r.json()['error'])
        self.assertFalse(Venta.objects.exists())

    def test_sin_permiso_el_precio_normal_si_pasa(self):
        r = self.cobrar(self.sin_permiso, [{'id': self.pollo.pk, 'cantidad': 1, 'precio': 250}])
        self.assertEqual(r.status_code, 200, r.content)

    def test_solo_a_la_comida(self):
        r = self.cobrar(self.con_permiso, [{'id': self.refresco.pk, 'cantidad': 1, 'precio': 10}])
        self.assertEqual(r.status_code, 400)
        self.assertIn('solo a la comida', r.json()['error'])

    def test_precio_invalido(self):
        for malo in (0, -5, 'abc', 5000000):
            r = self.cobrar(self.con_permiso, [{'id': self.pollo.pk, 'cantidad': 1, 'precio': malo}])
            self.assertEqual(r.status_code, 400, malo)
        self.assertFalse(Venta.objects.exists())

    def test_cierre_cuenta_la_diferencia(self):
        self.cobrar(self.con_permiso, [{'id': self.pollo.pk, 'cantidad': 2, 'precio': 200}])
        r = resumen_dia(timezone.localdate())
        self.assertEqual((r['precio_cambiado_n'], r['precio_cambiado_dif']), (1, -100))

    # ---------- Mesas ----------
    def preparar_mesa(self):
        mesa = Mesa.objects.first()
        abrir(mesa.pk, usuario=self.con_permiso, nombre='Ana')
        cambiar_consumo(mesa.pk, self.pollo.pk, 2, usuario=self.con_permiso)
        return mesa

    def poner_precio(self, usuario, mesa, producto, precio):
        self.client.force_login(usuario)
        return self.client.post(reverse('mesas:precio', args=[mesa.pk]), json.dumps({'producto': producto.pk, 'precio': precio}),
                                content_type='application/json')

    def test_mesa_precio_especial_y_cobro(self):
        mesa = self.preparar_mesa()
        r = self.poner_precio(self.con_permiso, mesa, self.pollo, 175)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Consumo.objects.get(mesa=mesa).precio, 175)
        # cobra alguien sin el permiso: el precio ya lo autorizó quien lo puso
        self.client.force_login(self.sin_permiso)
        r = self.client.post(reverse('mesas:cobrar', args=[mesa.pk]), json.dumps({'metodo': 'Tarjeta'}),
                             content_type='application/json')
        self.assertEqual(r.status_code, 200, r.content)
        linea = Venta.objects.get().lineas.get()
        self.assertEqual((linea.precio, linea.precio_normal), (175, 250))

    def test_mesa_sin_permiso_no_cambia(self):
        mesa = self.preparar_mesa()
        r = self.poner_precio(self.sin_permiso, mesa, self.pollo, 100)
        self.assertEqual(r.status_code, 400)
        self.assertIsNone(Consumo.objects.get(mesa=mesa).precio)

    def test_mesa_volver_al_precio_normal(self):
        mesa = self.preparar_mesa()
        self.poner_precio(self.con_permiso, mesa, self.pollo, 100)
        self.poner_precio(self.con_permiso, mesa, self.pollo, None)
        self.assertIsNone(Consumo.objects.get(mesa=mesa).precio)

    def test_mesa_refresco_no(self):
        mesa = self.preparar_mesa()
        cambiar_consumo(mesa.pk, self.refresco.pk, 1, usuario=self.con_permiso)
        r = self.poner_precio(self.con_permiso, mesa, self.refresco, 10)
        self.assertEqual(r.status_code, 400)

    # ---------- Usuarios ----------
    def test_casilla_del_permiso_en_usuarios(self):
        dueno = User.objects.create_superuser('jefa', password='prueba-segura-123')
        self.client.force_login(dueno)
        r = self.client.get(reverse('usuarios:editar', args=[self.sin_permiso.pk]))
        self.assertContains(r, 'name="esp_precio_comida"')
        self.client.post(reverse('usuarios:editar', args=[self.sin_permiso.pk]),
                         {'username': 'caja2', 'is_active': 'on', 'perm_venta_directa': 'editar', 'esp_precio_comida': 'on'})
        from apps.usuarios.permisos import puede
        self.assertTrue(puede(User.objects.get(pk=self.sin_permiso.pk), 'precio_comida', 'editar'))
        r = self.client.get(reverse('usuarios:inicio'))
        self.assertContains(r, 'Cambiar precio de comida')
