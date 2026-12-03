from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.mesas import servicios as mesas
from apps.mesas.models import Mesa
from apps.ventas.servicios import VentaError, registrar_venta

from .models import Categoria, ComboItem, Producto


class PlatosTests(TestCase):
    def setUp(self):
        self.duena = User.objects.create_superuser('duena', password='prueba-segura-123')
        self.client.force_login(self.duena)
        self.cat = Categoria.objects.get(nombre='Comida')
        self.plato = Producto.objects.create(nombre='Plato del día', categoria=self.cat, precio=200, controla_stock=False)
        self.agua = Producto.objects.create(nombre='Agua', categoria=self.cat, precio=25, stock=5)

    def vender(self, p):
        return registrar_venta(usuario=self.duena, lineas=[{'id': p.pk, 'cantidad': 1}], metodo='Tarjeta')

    def test_agotar_y_devolver(self):
        url = reverse('productos:agotado', args=[self.plato.pk])
        r = self.client.post(url).json()
        self.assertEqual((r['agotado'], r['stock'][str(self.plato.pk)]), (True, 0))
        with self.assertRaises(VentaError):
            self.vender(self.plato)
        self.assertFalse(self.client.post(url).json()['agotado'])
        self.vender(self.plato)

    def test_al_otro_dia_vuelve_solo(self):
        self.plato.agotado_el = timezone.localdate() - timedelta(days=1)
        self.plato.save()
        self.vender(self.plato)

    def test_combo_con_plato_agotado(self):
        combo = Producto.objects.create(nombre='Combo', categoria=self.cat, precio=220, es_combo=True, controla_stock=False)
        ComboItem.objects.create(combo=combo, producto=self.plato)
        Producto.objects.filter(pk=self.plato.pk).update(agotado_el=timezone.localdate())
        combo = Producto.objects.get(pk=combo.pk)
        self.assertEqual(combo.estado_stock, 'agotado')
        with self.assertRaises(VentaError):
            self.vender(combo)

    def test_lo_de_inventario_no_se_marca(self):
        self.assertEqual(self.client.post(reverse('productos:agotado', args=[self.agua.pk])).status_code, 400)

    def test_mesa_ya_servida_se_puede_cobrar(self):
        m = Mesa.objects.first()
        mesas.abrir(m.pk, usuario=self.duena, nombre='Ana')
        mesas.cambiar_consumo(m.pk, self.plato.pk, 1, usuario=self.duena)
        Producto.objects.filter(pk=self.plato.pk).update(agotado_el=timezone.localdate())
        with self.assertRaises(mesas.MesaError):
            mesas.cambiar_consumo(m.pk, self.plato.pk, 1, usuario=self.duena)
        venta, _ = mesas.cobrar(m.pk, usuario=self.duena, metodo='Tarjeta')
        self.assertEqual(venta.subtotal, 200)

    def test_un_plato_no_guarda_costo(self):
        self.client.post(reverse('productos:nuevo'), {
            'nombre': 'Sancocho', 'categoria': self.cat.pk, 'precio': 250, 'costo': 90, 'activo': 'on',
            'comp-TOTAL_FORMS': 0, 'comp-INITIAL_FORMS': 0})
        p = Producto.objects.get(nombre='Sancocho')
        self.assertEqual((p.costo, p.dibujo), (0, 'plato'))
