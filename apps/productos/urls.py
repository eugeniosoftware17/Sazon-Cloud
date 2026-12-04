from django.urls import path

from . import views

app_name = 'productos'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('nuevo/', views.nuevo, name='nuevo'),
    path('catalogo/', views.buscar_catalogo, name='catalogo'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/eliminar/', views.eliminar, name='eliminar'),
    path('<int:pk>/agotado/', views.agotado, name='agotado'),
]
