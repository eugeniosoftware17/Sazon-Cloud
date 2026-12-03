from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.usuarios.permisos import guardar_permisos

from .models import Gasto


class GastosTests(TestCase):
    def setUp(self):
        self.duena = User.objects.create_superuser('duena', password='prueba-segura-123')
        self.hoy = timezone.localdate()
        self.client.force_login(self.duena)

    def test_anotar_y_totales(self):
        for que, monto, cat in [('Arroz', 2000, 'Comida'), ('Tanque', 900, 'Gas')]:
            r = self.client.post(reverse('gastos:nuevo'), {'concepto': que, 'monto': monto, 'fecha': self.hoy.isoformat(), 'categoria': cat})
            self.assertRedirects(r, reverse('gastos:inicio') + f'?mes={self.hoy:%Y-%m}')
        r = self.client.get(reverse('gastos:inicio'))
        self.assertEqual((r.context['comida'], r.context['otros'], r.context['total']), (2000, 900, 2900))
        self.assertContains(self.client.get(reverse('gastos:nuevo')), '<option value="Arroz">')

    def test_gasto_validaciones(self):
        manana = (self.hoy + timedelta(days=1)).isoformat()
        r = self.client.post(reverse('gastos:nuevo'), {'concepto': 'X', 'monto': '10', 'fecha': manana, 'categoria': 'Otros'})
        self.assertContains(r, 'La fecha no puede ser futura.', status_code=400)
        r = self.client.post(reverse('gastos:nuevo'), {'concepto': '', 'monto': '', 'fecha': self.hoy.isoformat(), 'categoria': 'Otros'})
        self.assertContains(r, 'Escribe qué compraste o pagaste.', status_code=400)

    def test_editar_y_eliminar_gasto(self):
        x = Gasto.objects.create(concepto='Hielo', monto=200, categoria='Comida', usuario=self.duena)
        self.client.post(reverse('gastos:editar', args=[x.pk]), {'concepto': 'Hielo', 'monto': '250', 'fecha': self.hoy.isoformat(), 'categoria': 'Comida'})
        x.refresh_from_db()
        self.assertEqual(x.monto, 250)
        self.client.post(reverse('gastos:eliminar', args=[x.pk]))
        self.assertFalse(Gasto.objects.exists())

    def test_solo_ver_no_registra_gastos(self):
        u = User.objects.create_user('ana', password='prueba-segura-123')
        guardar_permisos(u, {'gastos': 'ver'})
        self.client.force_login(u)
        r = self.client.get(reverse('gastos:inicio'))
        self.assertNotContains(r, '+ Anotar compra')
        r = self.client.post(reverse('gastos:nuevo'), {'concepto': 'X', 'monto': '10', 'fecha': self.hoy.isoformat(), 'categoria': 'Otros'})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Gasto.objects.exists())
