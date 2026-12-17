'use strict';

/* ======================================================================
   EcoRAEE Cloud · interfaz web (HTML, CSS y JavaScript sin framework)

   Idea central: cada persona ve primero «Inicio», una lista de lo que le
   toca hacer ahora, con un botón por tarea. Todo lo demás (lista completa
   de equipos, red, auditoría) queda en pestañas secundarias.
   ====================================================================== */

// Iconos Lucide (licencia ISC) como trazos SVG.
const ICONOS = {
  inicio: '<path d="M3 10l9-7 9 7v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
  grafico: '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
  caja: '<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>',
  equipo: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  camion: '<path d="M14 18V6H2v12h2"/><path d="M14 9h4l4 4v5h-2"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="18" r="2"/><path d="M9 18h6"/>',
  red: '<circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="12" cy="18" r="2"/><path d="M7 6h10M6 8l5 8M18 8l-5 8"/>',
  escudo: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  basura: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/>',
  subir: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5"/><path d="M12 3v12"/>',
  mas: '<path d="M12 5v14M5 12h14"/>',
  cerrar: '<path d="M18 6L6 18M6 6l12 12"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  alerta: '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
  archivo: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  enviar: '<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4 20-7z"/>',
  ojo: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
  candado: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  reciclar: '<path d="M7 19H4.8a1.8 1.8 0 0 1-1.6-2.7L7 9.5"/><path d="M11 19h8.2a1.8 1.8 0 0 0 1.6-2.7l-1.2-2.1"/><path d="M14 16l-3 3 3 3"/><path d="M8.3 13.6L7 9.5l-4.3 1.2"/><path d="M9.3 5.6l1.1-1.9a1.8 1.8 0 0 1 3.1 0l3.9 6.8"/><path d="M13.4 9.8l4.1 1.2 1.2-4.3"/>',
  lupa: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
  flecha: '<path d="M9 18l6-6-6-6"/>',
  estetoscopio: '<path d="M9 11l2 2 4-4"/><rect x="3" y="3" width="18" height="18" rx="3"/>',
};

const NOMBRES = {
  estado: {
    registrado: 'Esperando recolección', recolectado: 'En centro de acopio', evaluado: 'Evaluado',
    en_reacondicionamiento: 'En el taller', en_reciclaje: 'En la planta de reciclaje', en_disposicion: 'En disposición final',
    asignado: 'Entregado a beneficiario', valorizado: 'Materiales recuperados', cerrado: 'Cerrado',
  },
  clasificacion: { reutilizable: 'Reutilizable', reparable: 'Reparable', reciclable: 'Reciclable', no_recuperable: 'No recuperable' },
  categoria: { computo: 'Cómputo', pantallas: 'Pantallas', telefonia: 'Telefonía', otros: 'Otros' },
  condicion: { funcional: 'Funciona bien', falla_menor: 'Falla menor', falla_mayor: 'Falla mayor', inservible: 'No funciona' },
  borrado: { borrado_seguro: 'Borré los datos de forma segura', sin_almacenamiento: 'No tiene almacenamiento', destruccion_en_planta: 'El disco se destruye en la planta' },
  rol: {
    admin: 'Administración', generador: 'Generador', operador: 'Operador de acopio', tecnico: 'Técnico',
    coordinador: 'Coordinador', gestor: 'Gestor de tratamiento', beneficiario: 'Beneficiario',
  },
  tipo: { acopio: 'Centro de acopio', reacondicionamiento: 'Taller', reciclaje: 'Planta de reciclaje', disposicion: 'Disposición final', beneficiario: 'Beneficiario' },
  proposito: { registro: 'Registro', evaluacion: 'Evaluación', transferencia: 'Llegada', cierre: 'Cierre' },
};

// Qué hace cada clasificación, en palabras simples (ayuda al técnico a decidir).
const AYUDA_CLASIFICACION = {
  reutilizable: 'Funciona. Se dona tal como está.',
  reparable: 'Tiene arreglo. Va al taller.',
  reciclable: 'No conviene repararlo. Va a la planta.',
  no_recuperable: 'Peligroso o sin valor. Va a disposición final.',
};

// Una frase por rol: qué trabajo hace en la plataforma.
const TRABAJO = {
  generador: 'Registras los equipos que entregas y ves por dónde van.',
  operador: 'Recibes en tu centro los lotes y los equipos que llegan.',
  tecnico: 'Revisas cada equipo recolectado y decides qué pasa con él.',
  coordinador: 'Envías cada equipo a su destino y cierras su recorrido.',
  gestor: 'Recibes los equipos en tu centro, los tratas y cierras su recorrido.',
  beneficiario: 'Confirmas los equipos que recibe tu institución.',
  admin: 'Ves toda la red, sus indicadores y la auditoría.',
};

// Recorrido de un equipo en 6 etapas, para la barra de progreso.
const ETAPAS = ['Registrado', 'Recolectado', 'Evaluado', 'En tratamiento', 'Destino final', 'Cerrado'];
const ETAPA = {
  registrado: 0, recolectado: 1, evaluado: 2, en_reacondicionamiento: 3, en_reciclaje: 3,
  en_disposicion: 4, asignado: 4, valorizado: 4, cerrado: 5,
};
const SIGUIENTE = {
  registrado: 'El operador del centro de acopio debe recibirlo.',
  recolectado: 'Un técnico debe evaluarlo.',
  evaluado: 'El coordinador debe enviarlo a su destino.',
  en_reacondicionamiento: 'Se repara en el taller. Después el coordinador lo envía a una escuela o a reciclaje.',
  en_reciclaje: 'La planta debe confirmar que recuperó los materiales.',
  en_disposicion: 'Falta cerrar el recorrido con el acta de disposición.',
  asignado: 'El coordinador cierra el recorrido con el acta de entrega.',
  valorizado: 'Falta cerrar el recorrido con el acta de la planta.',
  cerrado: 'Recorrido completo. El equipo ya no admite cambios.',
};
const ESTADOS_FINALES = ['asignado', 'valorizado', 'en_disposicion'];
const RECEPTORES = ['operador', 'gestor', 'beneficiario'];

// Pestañas. La primera siempre es «Inicio»: lo que le toca hacer a cada rol.
const SECCIONES = [
  { id: 'inicio', nombre: 'Inicio', icono: 'inicio' },
  { id: 'equipos', nombre: 'Equipos', icono: 'equipo' },
  { id: 'lotes', nombre: 'Lotes', icono: 'caja', roles: ['admin'] },
  { id: 'traslados', nombre: 'Traslados', icono: 'camion', roles: ['coordinador', 'admin'] },
  { id: 'red', nombre: 'Red y capacidad', icono: 'red', roles: ['coordinador', 'admin'] },
  { id: 'auditoria', nombre: 'Auditoría', icono: 'escudo', roles: ['admin'] },
];

const estadoApp = { token: leerToken(), yo: null, seccion: location.hash.slice(1) || 'inicio', busqueda: '', filtro: '' };
const urlsEvidencia = new Map();
const $ = id => document.getElementById(id);

/* ---------------------------------------------------------------- utilidades */
function leerToken() {
  try { return sessionStorage.getItem('ecoraee-token') || ''; } catch { return ''; }
}
function guardarToken(valor) {
  estadoApp.token = valor;
  try { valor ? sessionStorage.setItem('ecoraee-token', valor) : sessionStorage.removeItem('ecoraee-token'); } catch { /* sin almacenamiento */ }
}

function icono(nombre) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('class', 'icono');
  svg.setAttribute('aria-hidden', 'true');
  svg.innerHTML = ICONOS[nombre];
  return svg;
}

// h('button', {class: 'boton', onclick}, 'texto', otroNodo)
function h(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos || {})) {
    if (valor === undefined || valor === null || valor === false) continue;
    if (clave.startsWith('on')) nodo.addEventListener(clave.slice(2), valor);
    else if (clave === 'class') nodo.className = valor;
    else if (clave in nodo && clave !== 'list') nodo[clave] = valor;
    else nodo.setAttribute(clave, valor === true ? '' : valor);
  }
  for (const hijo of hijos.flat()) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    nodo.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
  }
  return nodo;
}

function boton(texto, alHacerClic, { clase = '', icon, tipo = 'button' } = {}) {
  return h('button', { type: tipo, class: `boton ${clase}`, onclick: alHacerClic }, icon && icono(icon), texto);
}

function botonIcono(nombreIcono, etiqueta, alHacerClic, clase = '') {
  return h('button', { type: 'button', class: `icono-boton ${clase}`, 'aria-label': etiqueta, title: etiqueta, onclick: alHacerClic },
    icono(nombreIcono));
}

const kg = valor => Number(valor).toLocaleString('es-EC', { maximumFractionDigits: 1 }) + ' kg';
const pct = valor => Number(valor).toLocaleString('es-EC', { maximumFractionDigits: 1 }) + ' %';
const fecha = valor => new Date(valor).toLocaleString('es-EC', { dateStyle: 'medium', timeStyle: 'short' });
const fechaCorta = valor => new Date(valor).toLocaleDateString('es-EC', { day: 'numeric', month: 'short' });

function etiquetaEstado(estado) {
  const clase = estado === 'cerrado' ? 'ok' : estado === 'registrado' ? 'neutra' : 'activa';
  return h('span', { class: `etiqueta ${clase}` }, NOMBRES.estado[estado] || estado);
}

function progreso(estado) {
  const etapa = ETAPA[estado] ?? 0;
  return h('span', { class: 'mini-progreso', title: `Etapa ${etapa + 1} de ${ETAPAS.length}: ${ETAPAS[etapa]}`, 'aria-hidden': 'true' },
    ...ETAPAS.map((_, i) => h('i', { class: i <= etapa ? 'hecho' : '' })));
}

function aviso(texto, tipo = 'ok') {
  const nodo = h('div', { class: `aviso ${tipo}` }, icono(tipo === 'ok' ? 'check' : 'alerta'), texto);
  $('avisos').append(nodo);
  setTimeout(() => nodo.remove(), 4500);
}

// Muestra el estado de carga en un botón mientras se ejecuta la acción.
async function conCarga(btn, accion) {
  btn.disabled = true;
  btn.classList.add('cargando');
  try { return await accion(); }
  finally { btn.disabled = false; btn.classList.remove('cargando'); }
}

function vacio(nombreIcono, texto, ...extra) {
  return h('div', { class: 'vacio' }, icono(nombreIcono), h('p', {}, texto), ...extra);
}

/* ---------------------------------------------------------------- API */
async function api(ruta, { metodo = 'GET', json, form } = {}) {
  const opciones = { method: metodo, headers: {} };
  if (estadoApp.token) opciones.headers.Authorization = 'Bearer ' + estadoApp.token;
  if (json !== undefined) {
    opciones.headers['Content-Type'] = 'application/json';
    opciones.body = JSON.stringify(json);
  }
  if (form) opciones.body = form;
  const respuesta = await fetch('/api' + ruta, opciones);
  if (respuesta.status === 401 && ruta !== '/login') {
    guardarToken('');
    mostrarIngreso();
    throw new Error('Tu sesión terminó. Inicia sesión otra vez.');
  }
  if (respuesta.status === 204) return null;
  const tipo = respuesta.headers.get('content-type') || '';
  if (!tipo.includes('application/json')) {
    if (!respuesta.ok) throw new Error('No se pudo completar la operación.');
    return respuesta;
  }
  const datos = await respuesta.json();
  if (!respuesta.ok) throw new Error(datos.error || (Array.isArray(datos.detail) ? 'Revisa los datos ingresados.' : 'No se pudo completar la operación.'));
  return datos;
}

// Devuelve una URL que el navegador puede mostrar: enlace firmado de S3 o archivo local.
async function urlEvidencia(id) {
  if (urlsEvidencia.has(id)) return urlsEvidencia.get(id);
  const resultado = await api(`/evidencias/${id}/archivo`);
  const url = resultado instanceof Response ? URL.createObjectURL(await resultado.blob()) : resultado.url;
  urlsEvidencia.set(id, url);
  if (!(resultado instanceof Response)) setTimeout(() => urlsEvidencia.delete(id), 100000);
  return url;
}

/* ---------------------------------------------------------------- diálogos */
function confirmar({ titulo, texto, si = 'Eliminar', no = 'Conservar', iconoNombre = 'basura', peligro = true }) {
  const dialogo = $('confirmar');
  $('confirmar-titulo').textContent = titulo;
  $('confirmar-texto').textContent = texto;
  $('confirmar-si').textContent = si;
  $('confirmar-si').className = `boton ${peligro ? 'peligro' : 'primario'}`;
  $('confirmar-no').textContent = no;
  $('confirmar-icono').replaceChildren(icono(iconoNombre));
  $('confirmar-icono').classList.toggle('peligro', peligro);
  dialogo.showModal();
  $('confirmar-no').focus();
  return new Promise(resolver => {
    const terminar = valor => {
      dialogo.close();
      $('confirmar-si').onclick = $('confirmar-no').onclick = dialogo.oncancel = null;
      resolver(valor);
    };
    $('confirmar-si').onclick = () => terminar(true);
    $('confirmar-no').onclick = () => terminar(false);
    dialogo.oncancel = () => terminar(false);
  });
}

function abrirVisor(url, nombre) {
  $('visor-imagen').src = url;
  $('visor-imagen').alt = 'Evidencia ' + nombre;
  $('visor-nombre').textContent = nombre;
  $('visor').showModal();
}

// Diálogo de una sola tarea: título, explicación corta y el formulario.
function abrirTarea(titulo, explicacion, ...contenido) {
  const dialogo = $('editor');
  dialogo.replaceChildren(
    h('div', { class: 'dialogo-cabecera' },
      h('div', {}, h('h2', {}, titulo), explicacion && h('p', { class: 'suave' }, explicacion)),
      botonIcono('cerrar', 'Cancelar', () => dialogo.close())),
    ...contenido);
  if (!dialogo.open) dialogo.showModal();
  return () => dialogo.close();
}

/* ---------------------------------------------------------------- subida con vista previa */
function crearSubida(texto = 'Toca para elegir una foto o PDF, o arrástralo aquí') {
  let archivo = null;
  let urlPrevia = null;
  const entrada = h('input', { type: 'file', accept: 'image/png,image/jpeg,application/pdf' });
  const previa = h('div');
  const zona = h('label', { class: 'subida' }, icono('subir'), h('span', {}, texto),
    h('small', {}, 'PNG, JPEG o PDF · máximo 5 MB'), entrada);

  function elegir(nuevo) {
    if (urlPrevia) URL.revokeObjectURL(urlPrevia);
    urlPrevia = null;
    archivo = nuevo || null;
    previa.replaceChildren();
    zona.hidden = Boolean(archivo);
    if (!archivo) { entrada.value = ''; return; }
    if (archivo.size > 5 * 1024 * 1024) {
      aviso('El archivo supera 5 MB. Elige uno más liviano.', 'error');
      elegir(null);
      return;
    }
    const miniatura = archivo.type.startsWith('image/')
      ? h('img', { src: (urlPrevia = URL.createObjectURL(archivo)), alt: '' })
      : h('span', { class: 'pdf' }, icono('archivo'));
    previa.append(h('div', { class: 'previa' }, miniatura,
      h('div', {}, h('strong', {}, archivo.name), h('small', {}, (archivo.size / 1024).toFixed(0) + ' KB · listo')),
      botonIcono('basura', 'Quitar archivo', () => elegir(null), 'borrar')));
  }

  entrada.addEventListener('change', () => elegir(entrada.files[0]));
  zona.addEventListener('dragover', evento => { evento.preventDefault(); zona.classList.add('encima'); });
  zona.addEventListener('dragleave', () => zona.classList.remove('encima'));
  zona.addEventListener('drop', evento => {
    evento.preventDefault();
    zona.classList.remove('encima');
    elegir(evento.dataTransfer.files[0]);
  });
  return {
    nodo: h('div', {}, zona, previa),
    archivo: () => archivo,
    formulario(extra = {}) {
      const datos = new FormData();
      datos.append('archivo', archivo);
      for (const [clave, valor] of Object.entries(extra)) datos.append(clave, valor);
      return datos;
    },
  };
}

// Grupo de opciones grandes (radio) con título y ayuda. Devuelve { nodo, valor() }.
function opciones(nombre, lista, { seleccion } = {}) {
  const nodo = h('div', { class: 'opciones', role: 'radiogroup' },
    ...lista.map(o => h('label', { class: `opcion ${o.deshabilitada ? 'deshabilitada' : ''}` },
      h('input', { type: 'radio', name: nombre, value: o.valor, checked: o.valor === seleccion, disabled: o.deshabilitada }),
      h('span', {}, h('strong', {}, o.titulo, o.insignia ? h('span', { class: 'insignia' }, o.insignia) : null),
        o.ayuda ? h('small', {}, o.ayuda) : null))));
  return { nodo, valor: () => nodo.querySelector('input:checked')?.value || '' };
}

/* ---------------------------------------------------------------- ingreso */
function mostrarIngreso() {
  $('app').hidden = true;
  $('perfil').hidden = true;
  estadoApp.turno = (estadoApp.turno || 0) + 1;
  $('vista').replaceChildren();
  for (const id of ['detalle', 'editor', 'confirmar', 'visor']) if ($(id).open) $(id).close();
  $('ingreso').hidden = false;
  setTimeout(() => $('form-ingreso').usuario.focus());
}

$('form-ingreso').addEventListener('submit', async evento => {
  evento.preventDefault();
  const form = evento.currentTarget;
  const btn = form.querySelector('button');
  $('error-ingreso').textContent = '';
  if (!form.usuario.value.trim() || !form.clave.value) {
    $('error-ingreso').textContent = 'Escribe tu usuario y tu contraseña.';
    return;
  }
  try {
    await conCarga(btn, async () => {
      const { token } = await api('/login', { metodo: 'POST', json: { usuario: form.usuario.value, clave: form.clave.value } });
      guardarToken(token);
      form.reset();
      estadoApp.seccion = 'inicio';
      await iniciar();
    });
  } catch (error) {
    $('error-ingreso').textContent = error.message;
  }
});

$('salir').addEventListener('click', async () => {
  try { await api('/logout', { metodo: 'POST' }); } catch { /* la sesión ya no existe */ }
  guardarToken('');
  estadoApp.yo = null;
  mostrarIngreso();
});

$('detalle').addEventListener('close', () => $('detalle').replaceChildren());
$('editor').addEventListener('close', () => $('editor').replaceChildren());
$('visor-cerrar').append(icono('cerrar'));
$('visor-cerrar').addEventListener('click', () => $('visor').close());
$('visor').addEventListener('click', evento => { if (evento.target === $('visor')) $('visor').close(); });

async function iniciar() {
  if (!estadoApp.token) return mostrarIngreso();
  try {
    estadoApp.yo = await api('/yo');
  } catch {
    return mostrarIngreso();
  }
  const yo = estadoApp.yo;
  $('ingreso').hidden = true;
  $('app').hidden = false;
  $('perfil').hidden = false;
  $('perfil-rol').replaceChildren(h('b', {}, yo.nombre), h('span', {}, NOMBRES.rol[yo.rol] + (yo.centro && yo.centro !== yo.nombre ? ' · ' + yo.centro : '')));
  $('saludo-titulo').textContent = `Hola, ${yo.nombre}`;
  $('saludo-texto').textContent = TRABAJO[yo.rol];
  pintarMenu();
  irA(estadoApp.seccion);
}

function seccionesVisibles() {
  return SECCIONES.filter(s => !s.roles || s.roles.includes(estadoApp.yo.rol));
}

function pintarMenu() {
  $('menu').replaceChildren(...seccionesVisibles().map(s =>
    h('button', { type: 'button', class: 'pestana', 'data-seccion': s.id, 'aria-current': 'false', onclick: () => irA(s.id) },
      icono(s.icono), h('span', {}, s.id === 'equipos' && estadoApp.yo.rol === 'generador' ? 'Mis equipos' : s.nombre),
      s.id === 'inicio' ? h('span', { class: 'contador', id: 'contador-pendientes', hidden: true }) : null)));
}

async function irA(seccion) {
  if (!seccionesVisibles().some(s => s.id === seccion)) seccion = 'inicio';
  estadoApp.seccion = seccion;
  if (location.hash !== '#' + seccion) history[location.hash ? 'pushState' : 'replaceState'](null, '', '#' + seccion);
  for (const b of $('menu').children) b.setAttribute('aria-current', b.dataset.seccion === seccion ? 'page' : 'false');
  // Cada carga tiene un turno: si el usuario cambia de pestaña o de sesión antes de que
  // termine, el resultado viejo se descarta y no pisa la vista nueva.
  const turno = estadoApp.turno = (estadoApp.turno || 0) + 1;
  const vista = $('vista');
  if (!vista.childElementCount) vista.replaceChildren(h('p', { class: 'cargando-texto' }, 'Cargando…'));
  const destino = h('div');
  try {
    await VISTAS[seccion](destino);
  } catch (error) {
    destino.replaceChildren(vacio('alerta', error.message, boton('Reintentar', () => irA(seccion))));
  }
  if (turno === estadoApp.turno) vista.replaceChildren(...destino.childNodes);
}

const recargarVista = () => irA(estadoApp.seccion);

/* ---------------------------------------------------------------- tareas por rol
   Cada grupo: { titulo, ayuda, items, accion?, info? }. Los grupos «info» no cuentan
   como pendientes: solo muestran lo que está en tu centro. */
async function grupos() {
  const { rol, centro_id: centro } = estadoApp.yo;
  const necesitaLotes = ['generador', 'operador'].includes(rol);
  const [lotes, equipos, traslados] = await Promise.all([
    necesitaLotes ? api('/lotes') : [],
    rol === 'generador' ? [] : api('/dispositivos'),
    rol === 'generador' ? [] : api('/transferencias'),
  ]);
  const enCamino = traslados.filter(t => t.estado === 'en_transito');
  const viajando = new Set(enCamino.map(t => t.dispositivo_id));
  const enMiCentro = d => d.centro_id === centro;
  const lista = [];

  const llegadas = () => ({
    titulo: 'Equipos que llegan a tu centro', ayuda: 'Cuando lleguen, confirma con una foto del equipo.',
    items: enCamino.map(t => itemTraslado(t, boton('Confirmar llegada', () => tareaLlegada(t), { clase: 'primario', icon: 'check' }))),
  });

  if (rol === 'generador') {
    lista.push({
      titulo: 'Mis lotes', ayuda: 'Un lote agrupa los equipos que entregas en una misma recolección.', info: true,
      cta: boton('Registrar un lote', tareaLote, { clase: 'primario grande', icon: 'mas' }),
      items: lotes.map(l => h('article', { class: 'tarea' },
        h('span', { class: 'tarea-icono' }, icono('caja')),
        h('div', { class: 'tarea-texto' }, h('strong', {}, l.codigo),
          h('small', {}, `${l.dispositivos} equipos · ${kg(l.peso_kg)} · ${new Date(l.fecha + 'T00:00').toLocaleDateString('es-EC')}`)),
        l.por_recibir ? h('span', { class: 'etiqueta neutra' }, 'Esperando recolección') : h('span', { class: 'etiqueta ok' }, 'Recolectado'))),
      vacio: 'Aún no registras lotes. Empieza con «Registrar un lote».',
    });
  }

  if (rol === 'operador') {
    lista.push({
      titulo: 'Lotes por recibir', ayuda: 'Pulsa «Recibir» cuando los equipos estén físicamente en tu centro.',
      items: lotes.filter(l => l.por_recibir).map(l => h('article', { class: 'tarea' },
        h('span', { class: 'tarea-icono' }, icono('caja')),
        h('div', { class: 'tarea-texto' }, h('strong', {}, l.codigo), h('small', {}, `${l.generador} · ${l.por_recibir} equipos · ${kg(l.peso_kg)}`)),
        boton('Recibir', evento => recibirLote(l, evento.currentTarget), { clase: 'primario', icon: 'check' }))),
    });
    lista.push(llegadas());
    lista.push(infoCentro(equipos.filter(d => enMiCentro(d) && d.estado !== 'cerrado'), 'Un técnico los evaluará y el coordinador decidirá su destino.'));
  }

  if (rol === 'tecnico') {
    lista.push({
      titulo: 'Equipos por evaluar', ayuda: 'Revisa el equipo y elige qué pasa con él. Puedes adjuntar una foto.',
      items: equipos.filter(d => d.estado === 'recolectado' && !viajando.has(d.id))
        .map(d => itemEquipo(d, boton('Evaluar', () => tareaEvaluar(d), { clase: 'primario', icon: 'estetoscopio' }))),
    });
    lista.push({
      titulo: 'Evaluados, esperando envío', ayuda: 'Si te equivocaste, aún puedes corregir la evaluación.', info: true,
      items: equipos.filter(d => d.estado === 'evaluado').map(d => itemEquipo(d, boton('Corregir', () => tareaEvaluar(d)))),
    });
  }

  if (rol === 'coordinador') {
    lista.push({
      titulo: 'Listos para enviar', ayuda: 'Ya están evaluados. Elige a qué centro van.',
      items: equipos.filter(d => ['evaluado', 'en_reacondicionamiento'].includes(d.estado) && !viajando.has(d.id))
        .map(d => itemEquipo(d, boton('Enviar', () => tareaEnviar(d), { clase: 'primario', icon: 'enviar' }))),
    });
    lista.push({
      titulo: 'Listos para cerrar', ayuda: 'Llegaron a su destino final. Cierra el recorrido con el acta o una foto.',
      items: equipos.filter(d => ESTADOS_FINALES.includes(d.estado))
        .map(d => itemEquipo(d, boton('Cerrar', () => tareaCerrar(d), { clase: 'primario', icon: 'candado' }))),
    });
    lista.push({
      titulo: 'En camino', ayuda: 'El centro de destino confirma la llegada.', info: true,
      items: enCamino.map(t => itemTraslado(t, null)),
    });
  }

  // El gestor ve solo las tareas del tipo de centro donde trabaja.
  const tipo = estadoApp.yo.tipo_centro;
  if (rol === 'gestor') {
    lista.push(llegadas());
    if (tipo === 'reciclaje') lista.push({
      titulo: 'Por valorizar', ayuda: 'Confirma cuando hayas recuperado los materiales del equipo.',
      items: equipos.filter(d => d.estado === 'en_reciclaje' && enMiCentro(d))
        .map(d => itemEquipo(d, boton('Valorizar', evento => tareaValorizar(d, evento.currentTarget), { clase: 'primario', icon: 'reciclar' }))),
    });
    if (tipo !== 'reacondicionamiento') lista.push({
      titulo: 'Listos para cerrar', ayuda: 'Cierra el recorrido con el acta o una foto.',
      items: equipos.filter(d => ['valorizado', 'en_disposicion'].includes(d.estado) && enMiCentro(d))
        .map(d => itemEquipo(d, boton('Cerrar', () => tareaCerrar(d), { clase: 'primario', icon: 'candado' }))),
    });
    if (tipo === 'reacondicionamiento') lista.push(infoCentro(equipos.filter(d => d.estado === 'en_reacondicionamiento' && enMiCentro(d)),
      'Repáralos aquí. Cuando estén listos, el coordinador los envía a una escuela o a reciclaje.'));
  }

  if (rol === 'beneficiario') {
    lista.push(llegadas());
    lista.push({
      titulo: 'Equipos recibidos', ayuda: 'Equipos que ya están en tu institución.', info: true,
      items: equipos.filter(d => enMiCentro(d)).map(d => itemEquipo(d, null)),
      vacio: 'Todavía no has recibido equipos.',
    });
  }
  return lista;
}

function infoCentro(equipos, ayuda) {
  return { titulo: 'En tu centro ahora', ayuda, info: true, items: equipos.map(d => itemEquipo(d, null)), vacio: 'No hay equipos en tu centro.' };
}

function itemEquipo(d, accion) {
  return h('article', { class: 'tarea' },
    h('span', { class: 'tarea-icono' }, icono('equipo')),
    h('button', { type: 'button', class: 'tarea-texto enlace', onclick: () => abrirDetalle(d.id), title: 'Ver la ficha de ' + d.codigo },
      h('strong', {}, d.codigo, ' ', h('span', { class: 'suave normal' }, d.descripcion || NOMBRES.categoria[d.categoria])),
      h('small', {}, [d.clasificacion && NOMBRES.clasificacion[d.clasificacion], kg(d.peso_kg), d.centro].filter(Boolean).join(' · '))),
    accion || etiquetaEstado(d.estado));
}

function itemTraslado(t, accion) {
  return h('article', { class: 'tarea' },
    h('span', { class: 'tarea-icono dorado' }, icono('camion')),
    h('button', { type: 'button', class: 'tarea-texto enlace', onclick: () => abrirDetalle(t.dispositivo_id), title: 'Ver la ficha de ' + t.codigo },
      h('strong', {}, t.codigo, ' ', h('span', { class: 'suave normal' }, t.descripcion)),
      h('small', {}, `${t.origen} → ${t.destino} · salió el ${fechaCorta(t.salida)}`)),
    accion || h('span', { class: 'etiqueta alerta' }, 'En camino'));
}

/* ---------------------------------------------------------------- vistas */
const VISTAS = {
  async inicio(vista) {
    if (estadoApp.yo.rol === 'admin') return vistaResumen(vista);
    const lista = await grupos();
    const pendientes = lista.filter(g => !g.info).reduce((n, g) => n + g.items.length, 0);
    const contador = $('contador-pendientes');
    if (contador) { contador.textContent = pendientes; contador.hidden = !pendientes; }

    const bloques = lista.filter(g => !g.info || g.items.length || g.cta || g.vacio).map(g => h('section', { class: `grupo ${g.info ? 'info' : ''}` },
      h('div', { class: 'grupo-cabecera' },
        h('div', {}, h('h2', {}, g.titulo, !g.info && g.items.length ? h('span', { class: 'contador' }, g.items.length) : null),
          h('p', { class: 'suave' }, g.ayuda)),
        g.cta || null),
      g.items.length ? h('div', { class: 'tareas' }, ...g.items)
        : h('p', { class: 'nada' }, g.vacio || 'Nada pendiente aquí.')));

    vista.replaceChildren(...[
      estadoApp.yo.rol !== 'generador' ? h('div', { class: `estado-general ${pendientes ? 'hay' : 'listo'}` },
        icono(pendientes ? 'alerta' : 'check'),
        pendientes ? `Tienes ${pendientes} ${pendientes === 1 ? 'tarea pendiente' : 'tareas pendientes'}.` : 'Todo al día. No tienes tareas pendientes.') : null,
      ...bloques].filter(Boolean));
  },

  async equipos(vista) {
    const equipos = await api('/dispositivos');
    const resultados = h('div', { class: 'tareas' });
    const contadorTexto = h('p', { class: 'suave' });

    function pintar() {
      const texto = estadoApp.busqueda.trim().toLowerCase();
      const lista = equipos.filter(d => (!estadoApp.filtro || d.estado === estadoApp.filtro)
        && (!texto || [d.codigo, d.descripcion, d.lote, d.centro].some(v => (v || '').toLowerCase().includes(texto))));
      contadorTexto.textContent = `${lista.length} de ${equipos.length} equipos`;
      resultados.replaceChildren(...(lista.length
        ? lista.map(d => h('button', { type: 'button', class: 'tarea fila-equipo', onclick: () => abrirDetalle(d.id) },
          h('span', { class: 'tarea-icono' }, icono('equipo')),
          h('span', { class: 'tarea-texto' },
            h('strong', {}, d.codigo, ' ', h('span', { class: 'suave normal' }, d.descripcion || NOMBRES.categoria[d.categoria])),
            h('small', {}, [`Lote ${d.lote}`, d.centro || 'Con el generador', kg(d.peso_kg)].join(' · '))),
          h('span', { class: 'fila-estado' }, etiquetaEstado(d.estado), progreso(d.estado)),
          icono('flecha')))
        : [vacio('lupa', equipos.length ? 'Ningún equipo coincide con la búsqueda.' : 'Aún no hay equipos registrados.')]));
    }

    const buscar = h('label', { class: 'buscador' }, icono('lupa'),
      h('input', { type: 'search', placeholder: 'Buscar por código, descripción, lote o centro', value: estadoApp.busqueda, 'aria-label': 'Buscar equipos',
        oninput: e => { estadoApp.busqueda = e.target.value; pintar(); } }));
    const filtro = h('select', { 'aria-label': 'Filtrar por estado', onchange: e => { estadoApp.filtro = e.target.value; pintar(); } },
      h('option', { value: '' }, 'Todos los estados'),
      ...Object.entries(NOMBRES.estado).map(([v, t]) => h('option', { value: v, selected: v === estadoApp.filtro }, t)));

    vista.replaceChildren(
      h('div', { class: 'grupo' },
        h('div', { class: 'grupo-cabecera' },
          h('div', {}, h('h2', {}, estadoApp.yo.rol === 'generador' ? 'Mis equipos' : 'Todos los equipos'),
            h('p', { class: 'suave' }, 'Toca un equipo para ver su recorrido, sus fotos y lo que puedes hacer con él.')),
          estadoApp.yo.rol === 'generador' ? boton('Registrar un lote', tareaLote, { clase: 'primario', icon: 'mas' }) : null),
        h('div', { class: 'barra-busqueda' }, buscar, filtro),
        contadorTexto,
        resultados));
    pintar();
  },

  async lotes(vista) {
    const lotes = await api('/lotes');
    vista.replaceChildren(h('section', { class: 'grupo' },
      h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Lotes'), h('p', { class: 'suave' }, 'Todas las entregas registradas por los generadores.'))),
      tabla(['Lote', 'Generador', 'Fecha', 'Equipos', 'Peso', 'Estado'], lotes.map(l => [
        h('strong', {}, l.codigo), l.generador, new Date(l.fecha + 'T00:00').toLocaleDateString('es-EC'), l.dispositivos, kg(l.peso_kg),
        l.por_recibir ? h('span', { class: 'etiqueta alerta' }, `${l.por_recibir} por recibir`) : h('span', { class: 'etiqueta ok' }, 'Recibido'),
      ]), 'Aún no hay lotes.')));
  },

  async traslados(vista) {
    const lista = await api('/transferencias');
    vista.replaceChildren(h('section', { class: 'grupo' },
      h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Traslados'), h('p', { class: 'suave' }, 'Todos los envíos entre centros. Toca una fila para ver el equipo.'))),
      tabla(['Equipo', 'Desde', 'Hacia', 'Peso', 'Salida', 'Estado'], lista.map(t => ({
        abrir: () => abrirDetalle(t.dispositivo_id),
        celdas: [h('strong', {}, t.codigo), t.origen, t.destino, kg(t.peso_kg), fecha(t.salida),
          t.estado === 'recibida' ? h('span', { class: 'etiqueta ok' }, 'Recibido') : h('span', { class: 'etiqueta alerta' }, 'En camino')],
      })), 'Todavía no hay traslados.')));
  },

  async red(vista) {
    const [escenarios, rutas, resumen] = await Promise.all([api('/escenarios'), api('/rutas'), api('/resumen')]);
    const resultado = h('div', { class: 'resultado-flujo' },
      h('p', { class: 'suave' }, 'Elige un escenario para calcular cuántos kilogramos al mes puede mover la red y qué rutas la limitan.'));

    async function calcular(escenario, btn) {
      for (const b of botones) b.setAttribute('aria-pressed', String(b === btn));
      await conCarga(btn, async () => {
        try {
          const r = await api(`/escenarios/${escenario.id}/flujo`, { metodo: 'POST' });
          const filas = r.rutas.filter(x => x.capacidad > 0).sort((a, b) => b.en_corte - a.en_corte || b.flujo - a.flujo);
          resultado.replaceChildren(
            h('div', { class: 'cifra' }, h('strong', {}, kg(r.flujo_maximo)), h('span', {}, `al mes como máximo en «${escenario.nombre}»`)),
            h('p', { class: 'suave' }, `${r.cuellos_de_botella.length} rutas marcadas como cuello de botella limitan el total. Solo ampliar esas rutas aumenta la capacidad de la red.`),
            tabla(['Desde', 'Hacia', 'Flujo', 'Capacidad', 'Uso', ''], filas.map(x => ({
              clase: x.en_corte ? 'corte' : '',
              celdas: [x.origen, x.destino, kg(x.flujo), kg(x.capacidad), barra(100 * x.flujo / x.capacidad, x.saturada),
                x.en_corte ? h('span', { class: 'etiqueta alerta' }, 'Cuello de botella') : x.saturada ? 'Llena' : ''],
            }))));
        } catch (error) { aviso(error.message, 'error'); }
      });
    }
    const botones = escenarios.map(e => {
      const b = boton(e.nombre, () => calcular(e, b), { icon: 'red', clase: 'escenario' });
      b.title = e.descripcion;
      return b;
    });

    vista.replaceChildren(
      h('section', { class: 'grupo' },
        h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, '¿Cuánto puede mover la red?'),
          h('p', { class: 'suave' }, 'Flujo máximo y corte mínimo (Edmonds-Karp) con la capacidad mensual de cada ruta.'))),
        h('div', { class: 'escenarios' }, ...botones),
        resultado),
      h('section', { class: 'grupo' },
        h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Ocupación de los centros'))),
        tablaInventario(resumen.inventario)),
      h('section', { class: 'grupo' },
        h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Uso de rutas este mes'))),
        tabla(['Desde', 'Hacia', 'Usado', 'Capacidad', 'Uso'], rutas.map(r => [r.origen, r.destino, kg(r.usado_kg), kg(r.capacidad_kg),
          barra(100 * r.usado_kg / r.capacidad_kg)]))));
  },

  async auditoria(vista) {
    const filas = await api('/auditoria');
    vista.replaceChildren(h('section', { class: 'grupo' },
      h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Auditoría'), h('p', { class: 'suave' }, 'Últimos 100 cambios en equipos, evaluaciones y traslados.'))),
      tabla(['Fecha', 'Tabla', 'Registro', 'Acción', 'Usuario', 'Estado'], filas.map(a => [
        fecha(a.fecha), a.tabla, a.registro, a.accion, a.usuario || 'Sistema',
        a.tabla === 'transferencia' ? h('span', { class: `etiqueta ${a.datos?.estado === 'recibida' ? 'ok' : 'alerta'}` }, a.datos?.estado === 'recibida' ? 'Recibido' : 'En camino')
          : a.datos?.estado ? etiquetaEstado(a.datos.estado) : '—',
      ]), 'Sin cambios registrados.')));
  },
};

async function vistaResumen(vista) {
  const { indicadores: ind, inventario, por_estado } = await api('/resumen');
  const metrica = (valor, texto) => h('div', { class: 'metrica' }, h('strong', {}, valor), h('span', {}, texto));
  vista.replaceChildren(
    h('div', { class: 'metricas' },
      metrica(ind.dispositivos, 'equipos registrados'),
      metrica(kg(ind.peso_kg), 'de residuos en la red'),
      metrica(pct(ind.trazabilidad_completa || 0), 'con recorrido cerrado'),
      metrica(ind.recuperables, 'equipos recuperables')),
    h('section', { class: 'grupo' },
      h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Equipos por etapa'))),
      h('div', { class: 'por-estado' }, ...por_estado.map(e => h('button', {
        type: 'button', class: `estado-caja ${e.total ? '' : 'cero'}`,
        onclick: () => { estadoApp.filtro = e.codigo; estadoApp.busqueda = ''; irA('equipos'); },
      }, h('strong', {}, e.total), h('span', {}, NOMBRES.estado[e.codigo] || e.nombre))))),
    h('section', { class: 'grupo' },
      h('div', { class: 'grupo-cabecera' }, h('div', {}, h('h2', {}, 'Ocupación de los centros'))),
      tablaInventario(inventario)));
}

function barra(porcentaje, llena = false) {
  const valor = Math.max(0, Math.min(100, Number(porcentaje) || 0));
  return h('div', { class: `barra ${llena || valor > 90 ? 'alta' : valor > 60 ? 'media' : ''}`, title: pct(valor) }, h('i', { style: `width:${valor}%` }));
}

function tablaInventario(inventario) {
  return tabla(['Centro', 'Tipo', 'Equipos', 'Carga', 'Ocupación'], inventario.map(c => [
    h('strong', {}, c.nombre), NOMBRES.tipo[c.tipo], c.dispositivos, kg(c.peso_kg),
    h('div', { class: 'ocupacion' }, barra(c.ocupacion), h('small', {}, `${pct(c.ocupacion)} de ${kg(c.capacidad_kg)}`)),
  ]));
}

// filas: arreglo de celdas, o { celdas, clase, abrir } para filas que se pueden abrir.
function tabla(columnas, filas, textoVacio = 'Sin datos.') {
  if (!filas.length) return h('p', { class: 'nada' }, textoVacio);
  return h('div', { class: 'tabla-contenedor' }, h('table', {},
    h('thead', {}, h('tr', {}, ...columnas.map(c => h('th', {}, c)))),
    h('tbody', {}, ...filas.map(f => {
      const { celdas, clase, abrir } = Array.isArray(f) ? { celdas: f } : f;
      return h('tr', {
        class: [clase, abrir && 'clic'].filter(Boolean).join(' '), tabindex: abrir ? 0 : null, onclick: abrir,
        onkeydown: abrir ? e => { if (e.key === 'Enter') abrir(); } : null,
      }, ...celdas.map(c => h('td', {}, c)));
    }))));
}

/* ---------------------------------------------------------------- tareas (un diálogo por acción) */
async function terminarTarea(cerrarDialogo, mensaje) {
  cerrarDialogo();
  aviso(mensaje);
  if ($('detalle').open && $('detalle').dataset.id) await abrirDetalle(Number($('detalle').dataset.id));
  recargarVista();
}

async function recibirLote(l, btn) {
  await conCarga(btn, async () => {
    try {
      const r = await api(`/lotes/${l.id}/recibir`, { metodo: 'POST' });
      aviso(`Recibiste ${r.recibidos} equipos del lote ${l.codigo}.`);
      recargarVista();
    } catch (error) { aviso(error.message, 'error'); }
  });
}

function tareaLote() {
  const equipos = h('div', { class: 'equipos-lote' });
  const error = h('p', { class: 'error', role: 'alert' });
  let contador = 0;
  // Código sugerido y único (se puede cambiar): LOTE-AAMMDD-HHMM y LOTE-…-1, -2…
  const ahora = new Date();
  const dos = n => String(n).padStart(2, '0');
  const sello = `${dos(ahora.getFullYear() % 100)}${dos(ahora.getMonth() + 1)}${dos(ahora.getDate())}-${dos(ahora.getHours())}${dos(ahora.getMinutes())}`;
  const codigoLote = 'LOTE-' + sello;

  function filaEquipo() {
    contador += 1;
    const n = contador;
    const fila = h('fieldset', { class: 'equipo-fila' },
      h('legend', {}, `Equipo ${n}`),
      h('label', { class: 'campo' }, 'Código', h('input', { name: 'codigo', value: `EQ-${sello}-${n}`, spellcheck: false, autocomplete: 'off', required: true, maxLength: 40 })),
      h('label', { class: 'campo' }, 'Tipo', h('select', { name: 'categoria' }, ...Object.entries(NOMBRES.categoria).map(([v, t]) => h('option', { value: v }, t)))),
      h('label', { class: 'campo' }, 'Peso (kg)', h('input', { name: 'peso_kg', type: 'number', min: '0.1', step: '0.1', inputMode: 'decimal', required: true })),
      h('label', { class: 'campo ancho-completo' }, 'Descripción (opcional)', h('input', { name: 'descripcion', placeholder: 'Ej.: Portátil sin cargador', maxLength: 200 })),
      botonIcono('basura', `Quitar equipo ${n}`, () => {
        if (equipos.childElementCount > 1) fila.remove();
        else aviso('El lote necesita al menos un equipo.', 'error');
      }, 'borrar quitar'));
    equipos.append(fila);
    fila.querySelector('[name=peso_kg]').focus();
  }

  const form = h('form', { class: 'formulario', novalidate: true },
    h('div', { class: 'fila-campos' },
      h('label', { class: 'campo' }, 'Código del lote', h('input', { name: 'codigo_lote', value: codigoLote, spellcheck: false, autocomplete: 'off', required: true })),
      h('label', { class: 'campo' }, 'Quién entrega', h('input', { name: 'generador', value: estadoApp.yo.nombre, required: true }))),
    equipos,
    h('div', {}, boton('Agregar otro equipo', filaEquipo, { icon: 'mas' })),
    error,
    h('div', { class: 'acciones' }, boton('Registrar lote', null, { clase: 'primario grande', icon: 'check', tipo: 'submit' })));

  form.addEventListener('submit', async evento => {
    evento.preventDefault();
    error.textContent = '';
    const dispositivos = [...equipos.children].map(f => ({
      codigo: f.querySelector('[name=codigo]').value.trim(),
      categoria: f.querySelector('[name=categoria]').value,
      descripcion: f.querySelector('[name=descripcion]').value.trim(),
      peso_kg: Number(f.querySelector('[name=peso_kg]').value),
    }));
    if (!form.codigo_lote.value.trim() || dispositivos.some(d => !d.codigo || !(d.peso_kg > 0))) {
      error.textContent = 'Completa el código del lote y el código y el peso de cada equipo.';
      return;
    }
    await conCarga(form.querySelector('[type=submit]'), async () => {
      try {
        await api('/lotes', { metodo: 'POST', json: { codigo: form.codigo_lote.value.trim(), generador: form.generador.value.trim(), dispositivos } });
        terminarTarea(cerrar, `Lote ${form.codigo_lote.value.trim().toUpperCase()} registrado. El centro de acopio lo recibirá.`);
      } catch (e) { error.textContent = e.message; }
    });
  });
  const cerrar = abrirTarea('Registrar un lote', 'Los códigos ya vienen puestos. Solo escribe el peso de cada equipo y, si quieres, una descripción.', form);
  setTimeout(filaEquipo);
}

function tareaEvaluar(d) {
  const condicion = opciones('condicion', Object.entries(NOMBRES.condicion).map(([valor, titulo]) => ({ valor, titulo })));
  const clasificacion = opciones('clasificacion', Object.entries(NOMBRES.clasificacion).map(([valor, titulo]) =>
    ({ valor, titulo, ayuda: AYUDA_CLASIFICACION[valor] })), { seleccion: d.clasificacion });
  const borrado = opciones('borrado', Object.entries(NOMBRES.borrado).map(([valor, titulo]) => ({ valor, titulo })));
  const avisoBorrado = h('p', { class: 'ayuda' }, 'Un equipo que se va a reutilizar o reparar debe salir con los datos borrados o sin almacenamiento.');
  const nota = h('textarea', { name: 'nota', maxLength: 500, placeholder: 'Opcional' });
  const foto = crearSubida('Foto del equipo (opcional)');
  const error = h('p', { class: 'error', role: 'alert' });

  // RN-09: si vuelve a manos de personas, no se permite «el disco se destruye en la planta».
  function revisarBorrado() {
    const vuelve = ['reutilizable', 'reparable'].includes(clasificacion.valor());
    const destruir = borrado.nodo.querySelector('input[value=destruccion_en_planta]');
    destruir.disabled = vuelve;
    destruir.closest('.opcion').classList.toggle('deshabilitada', vuelve);
    if (vuelve && destruir.checked) destruir.checked = false;
  }
  clasificacion.nodo.addEventListener('change', revisarBorrado);

  const guardar = boton('Guardar evaluación', async () => {
    error.textContent = '';
    if (!condicion.valor() || !clasificacion.valor() || !borrado.valor()) {
      error.textContent = 'Responde las tres preguntas: estado, destino y datos del donante.';
      return;
    }
    await conCarga(guardar, async () => {
      try {
        await api(`/dispositivos/${d.id}/evaluaciones`, { metodo: 'POST', json: {
          condicion: condicion.valor(), clasificacion: clasificacion.valor(), borrado_datos: borrado.valor(), nota: nota.value } });
        if (foto.archivo()) {
          try { await api(`/dispositivos/${d.id}/evidencias`, { metodo: 'POST', form: foto.formulario({ proposito: 'evaluacion' }) }); }
          catch (e) { aviso('La evaluación se guardó, pero la foto no: ' + e.message, 'error'); }
        }
        terminarTarea(cerrar, `${d.codigo} evaluado como ${NOMBRES.clasificacion[clasificacion.valor()].toLowerCase()}.`);
      } catch (e) { error.textContent = e.message; }
    });
  }, { clase: 'primario grande', icon: 'check' });

  const cerrar = abrirTarea(`Evaluar ${d.codigo}`, d.descripcion || NOMBRES.categoria[d.categoria],
    h('div', { class: 'formulario' },
      h('fieldset', {}, h('legend', {}, '1. ¿Cómo está el equipo?'), condicion.nodo),
      h('fieldset', {}, h('legend', {}, '2. ¿Qué pasa con él?'), clasificacion.nodo),
      h('fieldset', {}, h('legend', {}, '3. ¿Qué pasó con los datos del donante?'), avisoBorrado, borrado.nodo),
      h('label', { class: 'campo' }, 'Observaciones', nota),
      foto.nodo, error,
      h('div', { class: 'acciones' }, guardar)));
  revisarBorrado();
}

async function tareaEnviar(d) {
  let datos;
  try { datos = await api('/dispositivos/' + d.id); } catch (error) { return aviso(error.message, 'error'); }
  const destinos = datos.destinos;
  if (!destinos.length) {
    return abrirTarea(`Enviar ${d.codigo}`, null,
      vacio('alerta', 'Este equipo no tiene destinos disponibles ahora: puede que ya vaya en camino o que las rutas no tengan capacidad este mes.'));
  }
  const eleccion = opciones('destino', destinos.map((c, i) => ({
    valor: String(c.id), titulo: c.nombre, insignia: i === 0 ? 'Recomendado' : null,
    ayuda: `${NOMBRES.tipo[c.tipo]} · a esta ruta le quedan ${kg(c.disponible_kg)} este mes`,
  })), { seleccion: String(destinos[0].id) });
  const enviar = boton('Autorizar envío', async () => {
    await conCarga(enviar, async () => {
      try {
        const destino = destinos.find(c => String(c.id) === eleccion.valor());
        await api(`/dispositivos/${d.id}/transferencias`, { metodo: 'POST', json: { destino_id: Number(eleccion.valor()) } });
        terminarTarea(cerrar, `${d.codigo} va en camino a ${destino.nombre}.`);
      } catch (error) { aviso(error.message, 'error'); }
    });
  }, { clase: 'primario grande', icon: 'enviar' });
  const cerrar = abrirTarea(`Enviar ${d.codigo}`,
    `Clasificado como ${NOMBRES.clasificacion[datos.dispositivo.clasificacion]?.toLowerCase() || 'sin evaluar'}. Solo aparecen los destinos que permite su clasificación.`,
    h('div', { class: 'formulario' }, eleccion.nodo, h('div', { class: 'acciones' }, enviar)));
}

function tareaLlegada(t) {
  const subida = crearSubida('Foto del equipo recibido');
  const enviar = boton('Confirmar llegada', async () => {
    if (!subida.archivo()) return aviso('Sube una foto del equipo antes de confirmar.', 'error');
    await conCarga(enviar, async () => {
      try {
        await api(`/transferencias/${t.id}/recibir`, { metodo: 'POST', form: subida.formulario() });
        terminarTarea(cerrar, `Llegada de ${t.codigo} confirmada.`);
      } catch (error) { aviso(error.message, 'error'); }
    });
  }, { clase: 'primario grande', icon: 'check' });
  const cerrar = abrirTarea(`Confirmar llegada de ${t.codigo}`, `Viene desde ${t.origen}. La foto es obligatoria: prueba que el equipo llegó.`,
    h('div', { class: 'formulario' }, subida.nodo, h('div', { class: 'acciones' }, enviar)));
}

async function tareaValorizar(d, btn) {
  const ok = await confirmar({
    titulo: `¿Confirmas la valorización de ${d.codigo}?`, texto: 'Indica que ya recuperaste sus materiales en la planta.',
    si: 'Sí, confirmar', no: 'Volver', iconoNombre: 'reciclar', peligro: false,
  });
  if (!ok) return;
  await conCarga(btn, async () => {
    try {
      await api(`/dispositivos/${d.id}/valorizar`, { metodo: 'POST' });
      terminarTarea(() => {}, `${d.codigo} valorizado. Ya se puede cerrar su recorrido.`);
    } catch (error) { aviso(error.message, 'error'); }
  });
}

function tareaCerrar(d) {
  const subida = crearSubida('Acta o foto del destino final');
  const enviar = boton('Cerrar recorrido', async () => {
    if (!subida.archivo()) return aviso('El cierre necesita el acta o una foto del destino final.', 'error');
    const ok = await confirmar({
      titulo: `¿Cerrar el recorrido de ${d.codigo}?`, texto: 'Después del cierre el equipo ya no admite cambios.',
      si: 'Cerrar recorrido', no: 'Volver', iconoNombre: 'candado', peligro: false,
    });
    if (!ok) return;
    await conCarga(enviar, async () => {
      try {
        await api(`/dispositivos/${d.id}/cerrar`, { metodo: 'POST', form: subida.formulario() });
        terminarTarea(cerrar, `Recorrido de ${d.codigo} cerrado.`);
      } catch (error) { aviso(error.message, 'error'); }
    });
  }, { clase: 'primario grande', icon: 'candado' });
  const cerrar = abrirTarea(`Cerrar el recorrido de ${d.codigo}`, `${NOMBRES.estado[d.estado]}${d.centro ? ' · ' + d.centro : ''}. Es el último paso.`,
    h('div', { class: 'formulario' }, subida.nodo, h('div', { class: 'acciones' }, enviar)));
}

/* ---------------------------------------------------------------- ficha del equipo */
function cerrarDetalle() {
  if ($('detalle').open) $('detalle').close();
}

async function abrirDetalle(id) {
  let datos, traslados;
  try {
    [datos, traslados] = await Promise.all([api('/dispositivos/' + id), api('/transferencias').catch(() => [])]);
  } catch (error) { return aviso(error.message, 'error'); }
  const { dispositivo: d, historial, evaluaciones, evidencias, destinos } = datos;
  const viaje = traslados.find(t => t.dispositivo_id === d.id && t.estado === 'en_transito');
  const etapa = ETAPA[d.estado] ?? 0;
  const dialogo = $('detalle');
  dialogo.dataset.id = id;

  const pasos = h('ol', { class: 'pasos', 'aria-label': 'Recorrido del equipo' },
    ...ETAPAS.map((nombre, i) => h('li', { class: i < etapa || d.estado === 'cerrado' ? 'hecho' : i === etapa ? 'actual' : '', 'aria-current': i === etapa ? 'step' : null },
      h('span', { class: 'punto' }, i < etapa || d.estado === 'cerrado' ? icono('check') : String(i + 1)), h('small', {}, nombre))));

  const siguiente = viaje
    ? `Va en camino de ${viaje.origen} a ${viaje.destino}. ${viaje.destino} confirma la llegada con una foto.`
    : SIGUIENTE[d.estado];

  const acciones = accionesDelRol(d, destinos, viaje);

  dialogo.replaceChildren(...[
    h('div', { class: 'dialogo-cabecera' },
      h('div', {}, h('h2', { id: 'detalle-titulo' }, d.codigo, ' ', h('span', { class: 'suave normal' }, d.descripcion || NOMBRES.categoria[d.categoria])),
        h('p', {}, etiquetaEstado(d.estado), ' ', h('span', { class: 'suave' }, d.centro || 'Con el generador'))),
      botonIcono('cerrar', 'Cerrar ficha', cerrarDetalle)),
    pasos,
    h('div', { class: `siguiente ${viaje ? 'viaje' : ''}` }, icono(viaje ? 'camion' : d.estado === 'cerrado' ? 'check' : 'flecha'),
      h('div', {}, h('strong', {}, d.estado === 'cerrado' ? 'Listo' : 'Siguiente paso'), h('p', {}, siguiente))),
    acciones.length ? h('section', { class: 'tu-accion' }, h('h3', {}, 'Lo que puedes hacer'), h('div', { class: 'acciones izquierda' }, ...acciones)) : null,
    h('dl', { class: 'datos' },
      h('div', {}, h('dt', {}, 'Clasificación'), h('dd', {}, d.clasificacion ? NOMBRES.clasificacion[d.clasificacion] : 'Sin evaluar')),
      h('div', {}, h('dt', {}, 'Tipo'), h('dd', {}, NOMBRES.categoria[d.categoria])),
      h('div', {}, h('dt', {}, 'Peso'), h('dd', {}, kg(d.peso_kg)))),
    seccionEvidencias(d, evidencias),
    h('details', { class: 'historial' },
      h('summary', {}, `Historial completo (${historial.length} cambios${evaluaciones.length ? `, ${evaluaciones.length} ${evaluaciones.length === 1 ? 'evaluación' : 'evaluaciones'}` : ''})`),
      h('ol', { class: 'linea-tiempo' }, ...historial.map(x => h('li', {},
        h('strong', {}, NOMBRES.estado[x.hacia]), h('small', {}, [fecha(x.fecha), x.centro, x.usuario].filter(Boolean).join(' · '))))),
      evaluaciones.length ? h('div', {}, h('h3', {}, 'Evaluaciones'),
        ...evaluaciones.map(e => h('p', { class: 'evaluacion' },
          h('strong', {}, `${NOMBRES.condicion[e.condicion]} → ${NOMBRES.clasificacion[e.clasificacion]}`),
          h('small', {}, [NOMBRES.borrado[e.borrado_datos], e.tecnico, fecha(e.fecha), e.nota].filter(Boolean).join(' · '))))) : null),
  ].filter(Boolean));
  if (!dialogo.open) dialogo.showModal();
}

// Botones de la ficha: solo las acciones que tu rol puede hacer con este equipo ahora.
function accionesDelRol(d, destinos, viaje) {
  const { rol, centro_id: centro } = estadoApp.yo;
  const lista = [];
  if (viaje && RECEPTORES.includes(rol) && viaje.destino === estadoApp.yo.centro) {
    lista.push(boton('Confirmar llegada', () => tareaLlegada(viaje), { clase: 'primario', icon: 'check' }));
  }
  if (rol === 'tecnico' && ['recolectado', 'evaluado'].includes(d.estado) && !viaje) {
    lista.push(boton(d.estado === 'evaluado' ? 'Corregir evaluación' : 'Evaluar', () => tareaEvaluar(d), { clase: 'primario', icon: 'estetoscopio' }));
  }
  if (['coordinador', 'admin'].includes(rol) && destinos.length) {
    lista.push(boton('Enviar a otro centro', () => tareaEnviar(d), { clase: 'primario', icon: 'enviar' }));
  }
  if (rol === 'gestor' && d.estado === 'en_reciclaje' && d.centro_id === centro) {
    lista.push(boton('Confirmar valorización', e => tareaValorizar(d, e.currentTarget), { clase: 'primario', icon: 'reciclar' }));
  }
  if (ESTADOS_FINALES.includes(d.estado) && (['coordinador', 'admin'].includes(rol) || (rol === 'gestor' && d.centro_id === centro))) {
    lista.push(boton('Cerrar recorrido', () => tareaCerrar(d), { clase: 'primario', icon: 'candado' }));
  }
  return lista;
}

function seccionEvidencias(d, evidencias) {
  const galeria = h('div', { class: 'galeria' });
  for (const v of evidencias) {
    const marco = h('button', { type: 'button', class: 'ver', 'aria-label': 'Ver ' + v.nombre });
    const borrable = v.subida_por === estadoApp.yo.id && !['transferencia', 'cierre'].includes(v.proposito) && d.estado !== 'cerrado';
    galeria.append(h('figure', { class: 'miniatura' },
      h('span', { class: 'etiqueta proposito activa' }, NOMBRES.proposito[v.proposito]),
      marco,
      h('figcaption', { class: 'pie' }, h('span', { title: `${v.nombre} · ${v.autor}` }, v.nombre),
        borrable ? botonIcono('basura', 'Eliminar ' + v.nombre, async () => {
          const ok = await confirmar({ titulo: '¿Eliminar esta evidencia?', texto: `Se eliminará «${v.nombre}». Esta acción no se puede deshacer.` });
          if (!ok) return;
          try { await api('/evidencias/' + v.id, { metodo: 'DELETE' }); aviso('Evidencia eliminada.'); abrirDetalle(d.id); }
          catch (error) { aviso(error.message, 'error'); }
        }, 'borrar') : null)));
    // Cargar la miniatura real: la imagen se ve en la página, no como descarga.
    urlEvidencia(v.id).then(url => {
      if (v.tipo === 'application/pdf') {
        marco.append(h('span', { class: 'pdf' }, icono('archivo'), 'PDF'));
        marco.onclick = () => window.open(url, '_blank', 'noopener');
      } else {
        marco.append(h('img', { src: url, alt: v.nombre, loading: 'lazy' }));
        marco.onclick = () => abrirVisor(url, v.nombre);
      }
    }).catch(() => marco.append(h('span', { class: 'pdf' }, icono('alerta'), 'No disponible')));
  }

  let agregar = null;
  if (d.estado !== 'cerrado') {
    const subida = crearSubida();
    const subir = boton('Subir', async () => {
      if (!subida.archivo()) return aviso('Elige una foto o un PDF primero.', 'error');
      await conCarga(subir, async () => {
        try {
          await api(`/dispositivos/${d.id}/evidencias`, { metodo: 'POST',
            form: subida.formulario({ proposito: estadoApp.yo.rol === 'tecnico' ? 'evaluacion' : 'registro' }) });
          aviso('Evidencia subida.');
          abrirDetalle(d.id);
        } catch (error) { aviso(error.message, 'error'); }
      });
    }, { clase: 'primario', icon: 'subir' });
    agregar = h('details', { class: 'agregar' }, h('summary', {}, 'Agregar una foto o documento'),
      h('div', { class: 'formulario' }, subida.nodo, h('div', { class: 'acciones' }, subir)));
  }

  return h('section', { class: 'bloque' },
    h('h3', {}, `Fotos y documentos (${evidencias.length})`),
    evidencias.length ? galeria : h('p', { class: 'nada' }, 'Este equipo aún no tiene fotos ni documentos.'),
    agregar);
}

window.addEventListener('popstate', () => {
  const destino = location.hash.slice(1) || 'inicio';
  if (estadoApp.yo && SECCIONES.some(s => s.id === destino)) irA(destino);
});

iniciar();
