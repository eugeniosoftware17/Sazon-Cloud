# Sazón Cloud

Sistema Django para un comedor (un solo negocio). Salió del sistema de Carmen; aquel no se tocó.

## Cómo se lleva el control
Se controla **el dinero**, no las libras ni las porciones.
- **Platos**: no llevan inventario ni costo. En Venta directa, *Marcar agotado* los quita por ese día; al otro día vuelven solos.
  Una mesa que ya lo pidió se puede cobrar igual.
- **Compras y gastos** (`apps/gastos`): comida para cocinar, gas, sueldos, etc.
- **Refrescos, agua y lo que se vende por unidad**: llevan inventario. Sus compras se entran en Inventario, no en Compras y gastos.
- **Reportes → Lo que quedó**: ventas − comida comprada − costo de refrescos vendidos − otros gastos, por semana o por mes.

Lo demás (mesas, ventas, cierre del día, usuarios y permisos, recibo) funciona igual que en el de Carmen.

El logo es fijo: `templates/marca.html`. El nombre del negocio se pone en Configuración.
En una instalación nueva la propina legal y el ITBIS vienen activados: se apagan en Configuración.

## Cómo correrlo (PowerShell)
```powershell
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```
Abrir http://127.0.0.1:8000/

## Pruebas
```powershell
python manage.py test apps
```

## Primera vez en otra computadora
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # y poner una SECRET_KEY nueva
python manage.py migrate
python manage.py createsuperuser
```

## Stack
- Python 3.12 · Django 5.2 (LTS)
- SQLite por ahora (cambiar cuando se defina el hosting)

## Catálogo de Productos (opcional)
Al crear un producto, sugiere nombres con foto del catálogo de Cloud Tech System.
1. En el panel del catálogo, crea una clave en **Claves de API** y marca COMIDA y BEBIDAS.
2. En el `.env` pon `CATALOGO_URL` (la dirección del catálogo) y `CATALOGO_API_KEY`, y reinicia el sistema.
3. Cuando el negocio sube una foto propia, también se manda al catálogo y aparece allá en **Por revisar**.

Sin esos datos, o si el catálogo no responde, los productos se crean como siempre.
