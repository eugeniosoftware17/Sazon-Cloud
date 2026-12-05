"""runserver que reutiliza la conexión cuando la base es MySQL.

El runserver normal atiende cada página en un hilo nuevo y cada hilo abre su propia conexión.
Con la base en el hosting, abrir una conexión tarda ~0.5 s, así que cada cambio de módulo se sentía lento.
Atendiendo en un solo hilo, la conexión se abre una vez y se reutiliza (~0.08 s por página).
"""
from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as RunserverStatic


class Command(RunserverStatic):
    def handle(self, *args, **options):
        if settings.DATABASES['default']['ENGINE'].endswith('mysql'):
            options['use_threading'] = False
        super().handle(*args, **options)
