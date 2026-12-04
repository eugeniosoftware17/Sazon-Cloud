// Al escribir el nombre de un producto, sugiere los del Catálogo de Productos con su foto
(function () {
  var caja = document.getElementById('catalogo'), nombre = document.getElementById('id_nombre'),
      elegido = document.getElementById('id_catalogo'), categoria = document.getElementById('id_categoria'),
      foto = document.getElementById('fotoActual'), archivo = document.getElementById('id_foto'), espera, pedido;

  function aviso(texto) {
    var p = document.createElement('p');
    p.textContent = texto;
    caja.replaceChildren(p);
    caja.hidden = false;
  }

  function elegir(p) {
    nombre.value = p.nombre;
    if (p.categoria) categoria.value = p.categoria;
    if (p.elegido) {
      elegido.value = p.elegido;
      foto.src = p.foto;
      foto.hidden = false;
      archivo.value = '';
      var quitar = document.querySelector('[name=quitar_catalogo],[name=foto-clear]');
      if (quitar) quitar.checked = false;
    }
    caja.hidden = true;
    document.getElementById('id_precio').focus();
  }

  function mostrar(productos) {
    caja.replaceChildren.apply(caja, productos.map(function (p) {
      var b = document.createElement('button'), img = document.createElement(p.foto ? 'img' : 'span');
      b.type = 'button';
      if (p.foto) { img.src = p.foto; img.alt = ''; } else { img.className = 'sin-foto'; img.textContent = 'Sin foto'; }
      b.append(img, p.nombre);
      b.addEventListener('click', function () { elegir(p); });
      return b;
    }));
    caja.hidden = !productos.length;
  }

  nombre.addEventListener('input', function () {
    clearTimeout(espera);
    if (pedido) pedido.abort();
    var texto = nombre.value.trim();
    if (texto.length < 2) { caja.hidden = true; return; }
    espera = setTimeout(function () {
      pedido = new AbortController();
      fetch(caja.dataset.url + '?q=' + encodeURIComponent(texto), { signal: pedido.signal })
        .then(function (r) { return r.json(); })
        .then(function (d) { if (d.error) aviso(d.error + ' Puedes crear el producto normal.'); else mostrar(d.productos); })
        .catch(function () { /* se canceló porque siguió escribiendo */ });
    }, 350);
  });

  // si sube una foto propia, esa es la que vale
  archivo.addEventListener('change', function () {
    if (!archivo.files.length) return;
    elegido.value = '';
    foto.src = URL.createObjectURL(archivo.files[0]);
    foto.hidden = false;
  });
})();
