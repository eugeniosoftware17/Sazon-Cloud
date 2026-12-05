/* Sazón Cloud · Venta directa: pestañas, búsqueda, cuenta en pantalla, cobro y pre-cuenta.
   Los totales se muestran aquí, pero el servidor los vuelve a calcular al cobrar. */
(function () {
  'use strict';
  const { $, $$, money, esc, aviso } = window.Caja;
  const CFG = $('#config').dataset;
  const PROPINA = parseFloat(CFG.propina), ITBIS = parseFloat(CFG.itbis);
  const tarjetas = $$('.tarjeta[data-id]');
  if (!tarjetas.length) return;

  const prod = {};
  tarjetas.forEach(t => {
    prod[t.dataset.id] = { id: t.dataset.id, cat: t.dataset.cat, n: t.dataset.nombre, p: +t.dataset.precio, stock: +t.dataset.stock, plato: !!t.dataset.plato, img: t.querySelector('.img').innerHTML, el: t };
  });
  let cat = $('.pestana.activo') ? $('.pestana.activo').dataset.cat : null;
  let carrito = {}, precios = {}, metodo = 'Efectivo';  // precios: comida cobrada a otro precio en esta cuenta
  const CAMBIA_PRECIO = CFG.cambiaPrecio === '1';
  const pu = id => (id in precios ? precios[id] : prod[id].p);
  const movil = () => window.matchMedia('(max-width:900px)').matches;

  function totales() {
    const sub = Object.keys(carrito).reduce((s, id) => s + pu(id) * carrito[id], 0);
    const prop = Math.round(sub * PROPINA), itbis = Math.round(sub * ITBIS);
    return { sub, prop, itbis, total: sub + prop + itbis };
  }

  function filtrar() {
    const q = $('#buscar').value.trim().toLowerCase();
    let visibles = 0;
    tarjetas.forEach(t => {
      const p = prod[t.dataset.id];
      const ver = q ? p.n.toLowerCase().includes(q) : p.cat === cat;
      t.hidden = !ver; if (ver) visibles++;
    });
    $('#vacio').hidden = visibles > 0;
  }

  function pintarTarjeta(p) {
    const t = p.el, tag = $('.tag', t);
    const agotado = p.stock === 0, bajo = p.stock > 0 && p.stock <= +t.dataset.minimo;
    t.classList.toggle('agotado', agotado);
    t.dataset.stock = p.stock;
    if (tag) tag.remove();
    if (agotado || bajo) t.insertAdjacentHTML('beforeend', '<span class="tag">' + (agotado ? 'Agotado' : 'Quedan ' + p.stock) + '</span>');
  }

  function pintarCuenta() {
    const ids = Object.keys(carrito), t = totales();
    $('#lineas').innerHTML = ids.map(id => {
      const p = prod[id], q = carrito[id], cambiado = id in precios;
      const imp = money(pu(id) * q);
      const importe = p.plato && CAMBIA_PRECIO
        ? '<button class="imp editable' + (cambiado ? ' cambiado' : '') + '" data-precio="' + id + '" title="Toca para cambiar el precio de este plato"><span class="ed"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M14 6l4 4"/></svg>' + imp + '</span>' + (cambiado ? '<s>' + money(p.p * q) + '</s>' : '') + '</button>'
        : '<span class="imp">' + imp + '</span>';
      return '<li class="linea"><div class="mini">' + p.img + '</div><div class="dato"><b>' + esc(p.n) + '</b><div class="cant"><button data-menos="' + id + '" aria-label="Quitar uno">−</button><span>x' + q + '</span><button data-mas="' + id + '" aria-label="Agregar uno">+</button></div></div>' + importe + '</li>';
    }).join('');
    $('#cuentaVacia').hidden = ids.length > 0;
    $('#tSub').textContent = money(t.sub); $('#tProp').textContent = money(t.prop);
    $('#tItbis').textContent = money(t.itbis); $('#tTotal').textContent = money(t.total);
    $('#btnImprimir').disabled = !ids.length;
    $('#btnCobrar').disabled = !ids.length || $('#btnCobrar').hasAttribute('data-solo-ver');
    const cant = ids.reduce((a, id) => a + carrito[id], 0);
    $('#barraCarrito').hidden = !cant;
    $('#bcN').textContent = cant + (cant === 1 ? ' producto' : ' productos');
    $('#bcT').textContent = money(t.total);
    if (!cant) panel(false);
  }

  function agregar(id, n) {
    const p = prod[id], actual = carrito[id] || 0;
    if (n > 0 && p.stock >= 0 && actual + n > p.stock) {
      aviso(p.stock <= 0 ? p.n + (p.el.dataset.plato ? ': se acabó por hoy.' : ': agotado. Registra una entrada en Inventario.') : 'Solo quedan ' + p.stock + ' de ' + p.n);
      return;
    }
    carrito[id] = actual + n;
    if (carrito[id] <= 0) { delete carrito[id]; delete precios[id]; }
    pintarCuenta();
  }

  function panel(v) {
    const c = $('#cuenta'), f = $('#fondoPanel');
    if (v && !movil()) return;
    c.classList.toggle('abierta', v); f.classList.toggle('ver', v);
    document.body.classList.toggle('sin-scroll', v);
  }

  function imprimirPrecuenta() {
    // la arma el servidor con el mismo diseño del recibo (Configuración)
    const p = Object.keys(carrito).map(id => id + ':' + carrito[id] + (id in precios ? ':' + precios[id] : '')).join(',');
    if (p) window.Caja.imprimirUrl(CFG.precuenta + '?imprimir=1&p=' + encodeURIComponent(p));
  }

  function cobrar() {
    if (!Object.keys(carrito).length) return;
    Caja.cobrar({
      titulo: 'Cobrar venta', total: totales().total, metodo, url: CFG.cobrar, csrf: CFG.csrf,
      datos: () => ({ lineas: Object.keys(carrito).map(id => Object.assign({ id: +id, cantidad: carrito[id] }, id in precios ? { precio: precios[id] } : {})) }),
      onListo(res) {
        Object.keys(res.stock || {}).forEach(id => { if (prod[id]) { prod[id].stock = res.stock[id]; pintarTarjeta(prod[id]); } });
        carrito = {}; precios = {}; panel(false); pintarCuenta();
      }
    });
  }

  // "Marcar agotado": mientras está encendido, tocar un plato lo agota (o lo devuelve) en vez de venderlo
  const btnA = $('#btnAgotado');
  let marcando = false;
  function modoAgotado(v) {
    marcando = v;
    btnA.setAttribute('aria-pressed', String(v));
    btnA.textContent = v ? 'Listo' : 'Marcar agotado';
    btnA.classList.toggle('prim', v); btnA.classList.toggle('sec', !v);
    $('#modoAgotado').hidden = !v;
    $('#productos').classList.toggle('marcando', v);
  }
  function marcarAgotado(id) {
    fetch(CFG.agotado.replace('/0/', '/' + id + '/'), { method: 'POST', headers: { 'X-CSRFToken': CFG.csrf, 'Accept': 'application/json' } })
      .then(r => r.json()).then(res => {
        if (!res.ok) { aviso(res.error || 'No se pudo cambiar.'); return; }
        Object.keys(res.stock).forEach(k => { if (prod[k]) { prod[k].stock = res.stock[k]; pintarTarjeta(prod[k]); } });
        if (res.agotado && carrito[id]) { delete carrito[id]; delete precios[id]; pintarCuenta(); }
        aviso(prod[id].n + (res.agotado ? ': agotado por hoy' : ': disponible otra vez'));
      }).catch(() => aviso('Sin conexión. Inténtalo otra vez.'));
  }
  if (btnA) btnA.addEventListener('click', () => modoAgotado(!marcando));
  $('#productos').addEventListener('click', e => {
    const b = e.target.closest('.tarjeta'); if (!b) return;
    if (marcando) marcarAgotado(b.dataset.id); else agregar(b.dataset.id, 1);
  });
  $('#lineas').addEventListener('click', e => {
    const m = e.target.closest('[data-mas]'), n = e.target.closest('[data-menos]'), pr = e.target.closest('[data-precio]');
    if (m) agregar(m.dataset.mas, 1); if (n) agregar(n.dataset.menos, -1);
    if (pr) {
      const id = pr.dataset.precio;
      Caja.pedirPrecio({ nombre: prod[id].n, actual: pu(id), normal: prod[id].p, onOk(v) {
        if (v === null) delete precios[id]; else precios[id] = v;
        pintarCuenta();
      } });
    }
  });
  $('#pestanas').addEventListener('click', e => {
    const b = e.target.closest('.pestana'); if (!b) return;
    cat = b.dataset.cat; $('#buscar').value = '';
    $$('.pestana').forEach(x => { x.classList.toggle('activo', x === b); x.setAttribute('aria-selected', String(x === b)); });
    filtrar();
  });
  $('#btnVaciar').addEventListener('click', () => { if (!Object.keys(carrito).length) return; carrito = {}; precios = {}; pintarCuenta(); aviso('Cuenta vaciada'); });
  $('#metodos').addEventListener('click', e => {
    const b = e.target.closest('.metodo'); if (!b) return;
    metodo = b.dataset.metodo; $$('#metodos .metodo').forEach(x => x.classList.toggle('activo', x === b));
  });
  $('#btnCobrar').addEventListener('click', cobrar);
  $('#btnImprimir').addEventListener('click', imprimirPrecuenta);
  $('#buscar').addEventListener('input', filtrar);
  $('#buscar').addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { const p = $('.tarjeta:not([hidden]):not(.agotado)'); if (p) { agregar(p.dataset.id, 1); this.select(); } }
    if (e.key === 'Escape') { this.value = ''; filtrar(); this.blur(); }
  });
  $('#barraCarrito').addEventListener('click', () => panel(true));
  $('#cerrarPanel').addEventListener('click', () => panel(false));
  $('#fondoPanel').addEventListener('click', () => panel(false));
  window.addEventListener('resize', () => { if (!movil()) panel(false); });
  pintarCuenta();
})();
