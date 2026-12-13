'use strict';

const modules = {
  lotes: {
    title: 'Lotes', single: 'lote', description: 'Inventario y recorrido de cada lote.',
    fields: [
      ['codigo', 'Código', 'text'],
      ['categoria', 'Categoría', ['Computo', 'Pantallas', 'Telefonia', 'Otros']],
      ['peso_kg', 'Peso (kg)', 'number'],
      ['actor_id', 'Actor de origen', 'actores'],
      ['fecha', 'Fecha de registro', 'date'],
    ],
  },
  actores: {
    title: 'Actores', single: 'actor', description: 'Organizaciones que participan en la cadena de gestión.',
    fields: [
      ['nombre', 'Nombre', 'text'],
      ['tipo', 'Tipo', ['Generador', 'Acopio', 'Transportista', 'Gestor']],
      ['municipio', 'Municipio', 'text'],
    ],
  },
  movimientos: {
    title: 'Movimientos', single: 'movimiento', description: 'Eventos asociados con el recorrido de los lotes.',
    fields: [
      ['lote_id', 'Lote', 'lotes'],
      ['actor_id', 'Actor responsable', 'actores'],
      ['etapa', 'Etapa', ['Recoleccion', 'Transporte', 'Acopio', 'Valorizacion', 'Disposicion final']],
      ['fecha', 'Fecha del evento', 'date'],
      ['nota', 'Observaciones', 'textarea'],
    ],
  },
};

const labels = {
  Computo: 'Cómputo', Telefonia: 'Telefonía', Recoleccion: 'Recolección',
  Valorizacion: 'Valorización', 'Disposicion final': 'Disposición final',
};
const el = id => document.getElementById(id);
const editor = el('editor');
let active = 'lotes';
let records = null;
let editing = null;
let busy = false;
let authorization = '';
let evidenceLot;
const access = el('access');
const evidence = el('evidence');

function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(module, method = 'GET', id, data) {
  const options = { method };
  if (data !== undefined) {
    options.headers = { 'Content-Type': 'application/json' };
    options.body = JSON.stringify(data);
  }
  return request('/api/' + module + (id === undefined ? '' : '/' + id), options);
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers);
  headers.set('X-EcoRAEE-UI', '1');
  if (authorization) headers.set('Authorization', authorization);
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401) {
    if (!access.open) access.showModal();
    throw new Error('Verifica tu usuario y contraseña.');
  }
  if (response.status === 204) return;
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

async function showEvidence(row) {
  evidenceLot = row.id;
  el('evidence-title').textContent = 'Evidencias · ' + row.codigo;
  el('evidence-form').reset();
  evidence.showModal();
  await refreshEvidence(row.id);
}

async function refreshEvidence(lot, message = '') {
  const list = el('evidence-list');
  list.replaceChildren();
  el('evidence-status').textContent = message;
  const path = '/api/lotes/' + lot + '/evidencias';
  try {
    const files = await request(path);
    if (evidenceLot !== lot || !evidence.open) return;
    if (!files.length && !message) el('evidence-status').textContent = 'Este lote aún no tiene evidencias.';
    for (const file of files) {
      const item = element('li');
      const url = path + '/' + file.id;
      item.append(element('span', file.nombre + ' '),
        action('Abrir', async () => {
          const tab = window.open('about:blank', '_blank');
          if (tab) tab.opener = null;
          try {
            const result = await request(url + '?enlace=true');
            if (tab) tab.location.replace(result.url);
            else window.location.assign(result.url);
          } catch (error) {
            if (tab) tab.close();
            el('evidence-status').textContent = error.message;
          }
        }),
        action('Eliminar', async () => {
          if (!confirm('¿Eliminar esta evidencia?')) return;
          try {
            await request(url, { method: 'DELETE' });
            await refreshEvidence(lot, 'Evidencia eliminada.');
          } catch (error) {
            el('evidence-status').textContent = error.message;
          }
        }, 'danger'));
      list.append(item);
    }
  } catch (error) {
    el('evidence-status').textContent = error.message;
  }
}

async function refresh(message = '') {
  try {
    const names = Object.keys(modules);
    const values = await Promise.all(names.map(name => api(name)));
    records = Object.fromEntries(names.map((name, i) => [name, values[i]]));
    render();
    el('status').textContent = message;
  } catch (error) {
    el('status').textContent = [message, 'No se pudo actualizar la vista.', error.message].join(' ').trim();
    records = null;
    render();
    el('list').append(action('Reintentar', () => refresh()));
  }
}

function lookup(module, id) {
  const row = records[module].find(item => item.id === id);
  return row ? (row.nombre ?? row.codigo) : '#' + id;
}

function action(label, handler, css) {
  const button = element('button', label);
  button.type = 'button';
  button.addEventListener('click', handler);
  if (css) button.className = css;
  return button;
}

function render() {
  const config = modules[active];
  el('heading').textContent = config.title;
  el('description').textContent = config.description;
  el('create').textContent = '+ ' + (active === 'actores' ? 'Nuevo actor' : 'Nuevo ' + config.single);
  el('create').disabled = !records || busy;
  el('metrics').replaceChildren();
  el('list').replaceChildren();
  for (const button of document.querySelectorAll('[data-module]')) {
    button.setAttribute('aria-pressed', button.dataset.module === active);
  }
  if (!records) return;
  for (const [name, module] of Object.entries(modules)) {
    const card = element('div');
    card.className = 'metric';
    card.append(element('strong', records[name].length), module.title);
    el('metrics').append(card);
  }
  if (!records[active].length) {
    el('list').append(element('p', 'Aún no hay registros en este módulo.'));
    return;
  }
  const table = element('table');
  table.setAttribute('aria-label', config.title);
  el('list').append(table);
  const header = table.createTHead().insertRow();
  for (const title of [...config.fields.map(field => field[1]), 'Acciones']) {
    const cell = element('th', title);
    cell.scope = 'col';
    header.append(cell);
  }
  const body = table.createTBody();
  for (const row of records[active]) {
    const tr = body.insertRow();
    for (const [name, , type] of config.fields) {
      const value = row[name];
      tr.insertCell().textContent = type in records ? lookup(type, value) :
        Array.isArray(type) ? (labels[value] ?? value) : (value === '' ? '—' : value);
    }
    const controls = element('div');
    controls.className = 'actions';
    if (active === 'lotes') controls.append(action('Ver recorrido', () => showTrace(row)));
    if (active === 'lotes' && authorization) controls.append(action('Evidencias', () => showEvidence(row)));
    controls.append(action('Editar', () => openEditor(row)), action('Eliminar', () => remove(row), 'danger'));
    tr.insertCell().append(controls);
  }
}

function openEditor(row) {
  if (busy) return;
  const config = modules[active];
  editing = { module: active, id: row?.id };
  el('editor-title').textContent = (row ? 'Editar ' : 'Registrar ') + config.single;
  el('form-error').textContent = '';
  el('fields').replaceChildren();
  el('save').disabled = false;
  for (const [name, title, type] of config.fields) {
    const label = element('label', title);
    const relation = typeof type === 'string' && type in records;
    const select = relation || Array.isArray(type);
    const input = element(select ? 'select' : type === 'textarea' ? 'textarea' : 'input');
    input.name = name;
    input.required = type !== 'textarea';
    if (select) {
      const empty = element('option', 'Selecciona una opción');
      empty.value = '';
      input.append(empty);
      const values = relation ? records[type].map(item => [item.id, item.nombre ?? item.codigo])
        : type.map(value => [value, labels[value] ?? value]);
      for (const [value, caption] of values) {
        const option = element('option', caption);
        option.value = value;
        input.append(option);
      }
      if (!values.length) {
        el('form-error').textContent = 'Primero registra datos en ' + modules[type].title + '.';
        el('save').disabled = true;
      }
    } else if (type === 'textarea') {
      input.maxLength = 500;
    } else {
      input.type = type;
      if (type === 'text') input.maxLength = 120;
      if (type === 'number') {
        input.min = '0';
        input.max = '1000000';
        input.step = 'any';
      }
    }
    input.value = row?.[name] ?? '';
    label.append(input);
    el('fields').append(label);
  }
  editor.showModal();
}

async function save(event) {
  event.preventDefault();
  if (busy) return;
  const { module, id } = editing;
  const values = Object.fromEntries(new FormData(event.currentTarget));
  for (const [name, title, type] of modules[module].fields) {
    values[name] = values[name].trim();
    if (type === 'number' || type in records) values[name] = Number(values[name]);
    if (type === 'text' && !values[name] || type === 'number' && values[name] <= 0) {
      el('form-error').textContent = 'Verifica el campo ' + title + '.';
      return;
    }
  }
  busy = true;
  el('save').disabled = el('cancel').disabled = true;
  try {
    await api(module, id === undefined ? 'POST' : 'PUT', id, values);
    editor.close();
    await refresh('Registro guardado.');
  } catch (error) {
    el('form-error').textContent = error.message;
  } finally {
    busy = false;
    el('save').disabled = el('cancel').disabled = false;
    el('create').disabled = !records;
  }
}

async function remove(row) {
  if (busy || !confirm('¿Eliminar este registro?')) return;
  busy = true;
  el('create').disabled = true;
  try {
    await api(active, 'DELETE', row.id);
    await refresh('Registro eliminado.');
  } catch (error) {
    el('status').textContent = error.message;
  } finally {
    busy = false;
    el('create').disabled = !records;
  }
}

function showTrace(row) {
  el('trace-title').textContent = 'Recorrido · ' + row.codigo;
  const list = element('ol');
  list.append(element('li', row.fecha + ' · Registro del lote · ' + lookup('actores', row.actor_id)));
  const moves = records.movimientos.filter(move => move.lote_id === row.id)
    .sort((a, b) => a.fecha.localeCompare(b.fecha) || a.id - b.id);
  for (const move of moves) {
    const title = move.fecha + ' · ' + (labels[move.etapa] ?? move.etapa) + ' · ' + lookup('actores', move.actor_id);
    const item = element('li', title);
    if (move.nota) item.append(element('p', move.nota));
    list.append(item);
  }
  el('timeline').replaceChildren(list);
  el('trace').showModal();
}

document.querySelector('nav').addEventListener('click', event => {
  if (!event.target.dataset.module) return;
  active = event.target.dataset.module;
  el('status').textContent = '';
  if (records) render();
  else refresh();
});
el('create').addEventListener('click', () => openEditor());
el('cancel').addEventListener('click', () => editor.close());
editor.addEventListener('cancel', event => { if (busy) event.preventDefault(); });
el('form').addEventListener('submit', save);
el('access-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = new FormData(form);
  const bytes = new TextEncoder().encode(values.get('username') + ':' + values.get('password'));
  authorization = 'Basic ' + btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''));
  try {
    await api('lotes');
    form.reset();
    el('access-error').textContent = '';
    access.close();
    await refresh();
  } catch (error) {
    authorization = '';
    el('access-error').textContent = error.message;
  }
});
el('evidence-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const submit = form.querySelector('button');
  const lot = evidenceLot;
  submit.disabled = true;
  try {
    await request('/api/lotes/' + lot + '/evidencias', { method: 'POST', body: new FormData(form) });
    form.reset();
    await refreshEvidence(lot, 'Evidencia guardada.');
  } catch (error) {
    el('evidence-status').textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});
refresh();
