import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowDownUp, ArrowRight, BookOpen, ChevronDown, ChevronLeft, ChevronRight,
  ExternalLink, FileText, Home, MoreHorizontal, Package, Plus, Recycle, Search,
  Upload, Users, X,
} from 'lucide-react';
import './style.css';

const categories = ['Computo', 'Pantallas', 'Telefonia', 'Otros'];
const stages = ['Recoleccion', 'Transporte', 'Acopio', 'Valorizacion', 'Disposicion final'];
const names = { Computo: 'Cómputo', Telefonia: 'Telefonía', Recoleccion: 'Recolección',
  Valorizacion: 'Valorización', 'Disposicion final': 'Disposición final' };
const pretty = (value) => names[value] ?? value;
const localeDate = (value) => new Intl.DateTimeFormat('es-CO', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
}).format(new Date(value + 'T00:00:00Z'));
const modules = {
  lotes: {
    title: 'Lotes activos', nav: 'Lotes', collection: 'Inventario de lotes', single: 'lote', article: 'Nuevo',
    description: 'Consulta y registra el recorrido de los residuos electrónicos.', icon: Package,
    fields: [
      ['codigo', 'Código de lote', 'text'], ['categoria', 'Categoría', categories],
      ['peso_kg', 'Peso (kg)', 'number'], ['actor_id', 'Actor de origen', 'actores'],
      ['fecha', 'Fecha de registro', 'date'],
    ],
  },
  actores: {
    title: 'Actores', nav: 'Actores', collection: 'Directorio de actores', single: 'actor', article: 'Nuevo',
    description: 'Gestiona las organizaciones que participan en la cadena de recolección y aprovechamiento.', icon: Users,
    fields: [['nombre', 'Nombre', 'text'], ['tipo', 'Tipo', ['Generador', 'Acopio', 'Transportista', 'Gestor']],
      ['municipio', 'Municipio', 'text']],
  },
  movimientos: {
    title: 'Movimientos', nav: 'Movimientos', collection: 'Historial de movimientos', single: 'movimiento', article: 'Nuevo',
    description: 'Registra los cambios de etapa en el recorrido de cada lote.', icon: ArrowDownUp,
    fields: [['lote_id', 'Lote', 'lotes'], ['actor_id', 'Actor responsable', 'actores'], ['etapa', 'Etapa', stages],
      ['fecha', 'Fecha del movimiento', 'date'], ['nota', 'Observaciones', 'textarea']],
  },
};
const empty = { lotes: [], actores: [], movimientos: [] };
const pageSize = 7;
const normalize = (s) => String(s ?? '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
const today = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota',
  year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
const newest = (a, b) => b.fecha.localeCompare(a.fecha) || b.id - a.id;

async function request(path, auth, options = {}) {
  const headers = new Headers(options.headers);
  headers.set('X-EcoRAEE-UI', '1');
  if (auth) headers.set('Authorization', auth);
  const response = await fetch(path, { ...options, headers });
  if (response.status === 204) return;
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    throw Object.assign(new Error(result?.error ?? (response.status === 401
      ? 'Verifica tu usuario y contraseña.' : 'No se pudo completar la solicitud.')),
    { status: response.status });
  }
  return result;
}

function getRecords(auth, signal) {
  return Promise.all(Object.keys(modules).map(async (name) =>
    [name, await request('/api/' + name, auth, { signal })])).then(Object.fromEntries);
}

function Dialog({ title, onClose, children, busy = false }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return <dialog ref={ref} className="dialog" aria-labelledby="dialog-title"
    onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}>
    <div className="dialog-head"><h2 id="dialog-title">{title}</h2>
      <button type="button" className="icon-button" aria-label="Cerrar" onClick={onClose} disabled={busy}><X size={20}/></button>
    </div>
    {children}
  </dialog>;
}

function Editor({ module, row, records, busy, error, close, submit }) {
  const config = modules[module];
  const relationName = (item) => item.nombre ?? item.codigo;
  const missingRelation = config.fields.some(([, , kind]) => kind in records && !records[kind].length);
  return <Dialog title={(row ? 'Editar ' : 'Registrar ') + config.single} onClose={close} busy={busy}>
    <form onSubmit={(event) => {
      event.preventDefault();
      const fields = new FormData(event.currentTarget);
      submit(Object.fromEntries(config.fields.map(([key, , kind]) => [
        key, kind === 'number' || kind in records ? Number(fields.get(key)) : fields.get(key).trim(),
      ])));
    }}>
      <div className="form-grid">
        {config.fields.map(([key, label, kind]) => {
          const value = row?.[key] ?? (kind === 'date' ? today() : '');
          const options = Array.isArray(kind) ? kind.map((item) => [item, pretty(item)])
            : records[kind]?.map((item) => [item.id, relationName(item)]);
          return <label key={key} className={kind === 'textarea' || key === 'codigo' ? 'full' : ''}>
            {label}
            {options ? <select name={key} defaultValue={value} required>
              <option value="">Selecciona una opción</option>
              {options.map(([id, caption]) => <option key={id} value={id}>{caption}</option>)}
            </select> : kind === 'textarea'
              ? <textarea name={key} rows={3} defaultValue={value} maxLength={500}/>
              : <input name={key} type={kind} defaultValue={value} required
                min={kind === 'number' ? '0' : undefined} max={kind === 'number' ? '1000000' : undefined}
                step={kind === 'number' ? 'any' : undefined} maxLength={kind === 'text' ? 120 : undefined}/>}
          </label>;
        })}
      </div>
      {(error || missingRelation) && <p className="error" role="alert">{error ?? 'Registra primero los actores o lotes requeridos.'}</p>}
      <footer className="dialog-actions"><button type="button" onClick={close} disabled={busy}>Cancelar</button>
        <button className="primary" disabled={busy || missingRelation}>{busy ? 'Guardando…' : 'Guardar'}</button></footer>
    </form>
  </Dialog>;
}

function Activity({ events, code, actor, recent = false }) {
  if (!events.length) return <p className="muted">Aún no hay movimientos registrados.</p>;
  return <ol className="timeline">{events.map((event) => <li key={event.id}>
    <time dateTime={event.fecha}>{localeDate(event.fecha)}</time>
    <strong>{recent ? code(event.lote_id) : pretty(event.etapa)}</strong>
    <span>{recent ? pretty(event.etapa) + ' · ' : ''}{actor(event.actor_id)}</span>
    {!recent && event.nota && <span>{event.nota}</span>}
  </li>)}</ol>;
}

function LotDetail({ row, events, auth, actor, close, initialTab }) {
  const [tab, setTab] = useState(initialTab);
  const [files, setFiles] = useState(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const path = '/api/lotes/' + row.id + '/evidencias';
  async function refresh() { setFiles(await request(path, auth)); }
  useEffect(() => {
    if (tab !== 'evidencias') return;
    const controller = new AbortController();
    request(path, auth, { signal: controller.signal }).then(setFiles).catch((failure) => {
      if (failure.name !== 'AbortError') setError(failure.message);
    });
    return () => controller.abort();
  }, [auth, path, tab]);
  async function change(action, message) {
    setBusy(true);
    setError('');
    setStatus('');
    try { await action(); await refresh(); setStatus(message); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  async function openFile(file) {
    const popup = window.open('about:blank', '_blank');
    if (popup) popup.opener = null;
    try {
      const { url } = await request(path + '/' + file.id + '?enlace=true', auth);
      if (popup) popup.location.replace(url);
      else window.location.assign(url);
    } catch (failure) {
      popup?.close();
      setError(failure.message);
    }
  }
  const registered = { id: 'registro', etapa: 'Registro del lote', fecha: row.fecha, actor_id: row.actor_id };
  return <Dialog title={row.codigo} onClose={close} busy={busy}>
    <div className="tabs" aria-label="Detalle del lote">
      <button aria-pressed={tab === 'recorrido'} onClick={() => { setError(''); setTab('recorrido'); }}>Trazabilidad</button>
      {auth && <button aria-pressed={tab === 'evidencias'} onClick={() => setTab('evidencias')}>Evidencias</button>}
    </div>
    {tab === 'recorrido' ? <Activity events={[...events, registered]} actor={actor}/> : <>
      <form className="upload" onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const body = new FormData(form);
        if (body.get('archivo').size > 5 * 1024 * 1024) {
          setError('El archivo supera el máximo de 5 MiB.');
          return;
        }
        change(async () => { await request(path, auth, { method: 'POST', body }); form.reset(); }, 'Evidencia guardada.');
      }}>
        <label>Archivo PNG, JPEG o PDF (máx. 5 MiB)
          <input name="archivo" type="file" accept="image/png,image/jpeg,application/pdf" required disabled={busy}/>
        </label>
        <button className="primary" disabled={busy}><Upload size={16}/> Subir</button>
      </form>
      {files === null && !error && <p className="muted" role="status">Cargando evidencias…</p>}
      {files?.length === 0 && <p className="muted">Este lote aún no tiene evidencias.</p>}
      <ul className="file-list">{files?.map((file) => <li key={file.id}><FileText size={18}/>
        <span>{file.nombre}</span><button onClick={() => openFile(file)}>Abrir</button>
        <button className="danger" disabled={busy} onClick={() => {
          if (window.confirm('¿Eliminar esta evidencia?')) {
            change(() => request(path + '/' + file.id, auth, { method: 'DELETE' }), 'Evidencia eliminada.');
          }
        }}>Eliminar</button></li>)}</ul>
      {status && <p role="status">{status}</p>}
    </>}
    {error && <p className="error" role="alert">{error}</p>}
  </Dialog>;
}

function App() {
  const [module, setModule] = useState('lotes');
  const [records, setRecords] = useState(null);
  const [auth, setAuth] = useState('');
  const [login, setLogin] = useState(false);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('');
  const [page, setPage] = useState(1);
  const [overlay, setOverlay] = useState(null);
  const [menu, setMenu] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');
  const [reload, setReload] = useState(0);
  const data = records ?? empty;
  const config = modules[module];
  const alias = (name, id) => {
    const entry = data[name].find((row) => row.id === id);
    return entry?.nombre ?? entry?.codigo ?? '#' + id;
  };
  const actor = (id) => alias('actores', id);
  const code = (id) => alias('lotes', id);

  useEffect(() => {
    const controller = new AbortController();
    getRecords(auth, controller.signal).then(setRecords).catch((failure) => {
      if (failure.name === 'AbortError') return;
      if (failure.status === 401) setLogin(true);
      else setError(failure.message);
    });
    return () => controller.abort();
  }, [auth, reload]);

  function navigate(name) {
    setModule(name); setSearch(''); setFilter(''); setPage(1); setMenu(null);
  }
  function show(kind, row, initialTab) {
    setMenu(null); setFormError(''); setOverlay({ kind, row, initialTab });
  }
  function close() { setOverlay(null); setFormError(''); }
  async function mutate(method, values) {
    setBusy(true); setFormError(''); setError(''); setNotice('');
    const id = overlay.row?.id;
    const path = '/api/' + module + (id === undefined ? '' : '/' + id);
    try {
      const result = await request(path, auth, { method, ...(values && {
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
      }) });
      setRecords((previous) => ({ ...previous, [module]: method === 'POST'
        ? [...previous[module], result] : method === 'PUT'
          ? previous[module].map((row) => row.id === id ? result : row)
          : previous[module].filter((row) => row.id !== id) }));
      close();
      setNotice(method === 'DELETE' ? 'Registro eliminado.' : 'Registro guardado.');
    } catch (failure) {
      if (failure.status === 401) { close(); setLogin(true); }
      setFormError(failure.message);
    } finally { setBusy(false); }
  }
  async function authenticate(event) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const bytes = new TextEncoder().encode(values.get('username') + ':' + values.get('password'));
    const token = 'Basic ' + btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(''));
    setBusy(true); setFormError('');
    try {
      setRecords(await getRecords(token));
      setAuth(token);
      setLogin(false);
    } catch (failure) { setFormError(failure.message); }
    finally { setBusy(false); }
  }

  const recent = [...data.movimientos].sort(newest).slice(0, 4);
  const filterField = { lotes: 'categoria', actores: 'tipo', movimientos: 'etapa' }[module];
  const filterValues = config.fields.find(([key]) => key === filterField)[2];
  const cols = module === 'lotes' ? config.fields.slice(0, 4) : config.fields;
  function cell(row, key, kind) {
    const value = row[key];
    if (kind in data) return alias(kind, value);
    if (kind === 'date') return localeDate(value);
    if (kind === 'number') return new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 }).format(value) + ' kg';
    return pretty(value) || '—';
  }
  const visible = data[module].filter((row) => (!filter || row[filterField] === filter)
    && config.fields.some(([key, , kind]) => normalize(cell(row, key, kind)).includes(normalize(search))));
  const pages = Math.max(1, Math.ceil(visible.length / pageSize));
  const current = Math.min(page, pages);
  const start = (current - 1) * pageSize;
  const label = module === 'lotes' ? 'por código de lote, actor o categoría' : 'en ' + config.nav.toLowerCase();

  return <div className="layout" onClick={() => { if (menu !== null) setMenu(null); }}
    onKeyDown={(event) => { if (event.key === 'Escape') setMenu(null); }}>
    <aside className="sidebar">
      <div className="brand"><div className="brand-icon"><Recycle size={28}/></div><strong>EcoRAEE<br className="brand-break"/> Cloud</strong></div>
      <nav aria-label="Navegación principal">{Object.entries(modules).map(([name, m]) =>
        <button key={name} aria-current={module === name ? 'page' : undefined} onClick={() => navigate(name)}>
          <m.icon size={21}/><span>{name === 'lotes' ? 'Lotes activos' : m.nav}</span>
        </button>)}</nav>
      <a className="docs-link" href="/docs.html"><BookOpen size={20}/> Documentación API <ExternalLink size={14}/></a>
    </aside>
    <div className="workspace">
      <header className="top"><Home size={19}/><span>Gestión RAEE</span><span className="slash">/</span><strong>{config.nav}</strong></header>
      <main className="main">
        <div className="heading"><div><h1>{config.title}</h1><p>{config.description}</p></div>
          <button className="primary" disabled={!records} onClick={() => show('edit')}><Plus size={20}/> {config.article} {config.single}</button>
        </div>
        <div className="metrics" aria-label="Resumen">
          {[['lotes', 'Lotes registrados'], ['actores', 'Actores registrados'], ['movimientos', 'Movimientos']].map(([key, title]) => {
            const Icon = modules[key].icon;
            return <div className="metric" key={key}><div className="metric-icon"><Icon size={26}/></div>
              <div><strong>{records ? data[key].length : '—'}</strong><span>{title}</span></div></div>;
          })}
        </div>
        {notice && <p className="flash" role="status">{notice}</p>}
        {error && <p className="flash error" role="alert">{error} <button onClick={() => { setError(''); setReload(reload + 1); }}>Reintentar</button></p>}
        <div className={module === 'lotes' ? 'content-grid' : 'content-grid single'}>
          <section className="panel inventory">
            <h2>{config.collection}</h2>
            <div className="filters">
              <label className="search"><Search size={17}/><input type="search" aria-label={'Buscar ' + label}
                placeholder={'Buscar ' + label + '…'} value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }}/></label>
              <label className="filter"><select aria-label={'Filtrar por ' + filterField} value={filter}
                onChange={(event) => { setFilter(event.target.value); setPage(1); }}>
                <option value="">{module === 'lotes' ? 'Todas las categorías' : module === 'actores' ? 'Todos los tipos' : 'Todas las etapas'}</option>
                {filterValues.map((value) => <option key={value} value={value}>{pretty(value)}</option>)}
              </select><ChevronDown size={17}/></label>
            </div>
            <div className="table-wrap"><table><thead><tr>
              {cols.map(([key, title]) => <th key={key} scope="col">{module === 'lotes' ? ({
                codigo: 'Código', peso_kg: 'Peso', actor_id: 'Actor',
              }[key] ?? title) : title}</th>)}<th scope="col"><span className="sr-only">Acciones</span></th>
            </tr></thead><tbody>
              {visible.slice(start, start + pageSize).map((row) => <tr key={row.id}>
                {cols.map(([key, , kind]) => <td key={key}>{key === 'codigo'
                  ? <button className="record-link" onClick={() => show('detail', row, 'recorrido')}>{row.codigo}</button>
                  : cell(row, key, kind)}</td>)}
                <td className="row-actions"><button className="icon-button" aria-label={'Acciones de ' + (row.codigo ?? row.nombre ?? row.id)}
                  aria-expanded={menu === row.id} onClick={(event) => { event.stopPropagation(); setMenu(menu === row.id ? null : row.id); }}>
                  <MoreHorizontal size={20}/></button>
                  {menu === row.id && <div className="row-menu" onClick={(event) => event.stopPropagation()}>
                    {module === 'lotes' && <button onClick={() => show('detail', row, 'recorrido')}>Ver recorrido</button>}
                    {module === 'lotes' && auth && <button onClick={() => show('detail', row, 'evidencias')}>Evidencias</button>}
                    <button onClick={() => show('edit', row)}>Editar</button>
                    <button className="danger" onClick={() => show('delete', row)}>Eliminar</button>
                  </div>}
                </td>
              </tr>)}
              {!visible.length && <tr><td className="empty" colSpan={cols.length + 1}>
                {records ? (search || filter ? 'No encontramos registros para esta búsqueda.' : 'Aún no hay registros.') : (error ? 'Datos no disponibles.' : 'Cargando registros…')}
              </td></tr>}
            </tbody></table></div>
            <footer className="table-footer"><span>{visible.length ? `Mostrando ${start + 1}–${Math.min(start + pageSize, visible.length)} de ${visible.length}` : '0 registros'}</span>
              {pages > 1 && <div className="pagination">
                <button className="icon-button" aria-label="Página anterior" disabled={current === 1} onClick={() => setPage(current - 1)}><ChevronLeft size={16}/></button>
                <span>{current} / {pages}</span>
                <button className="icon-button" aria-label="Página siguiente" disabled={current === pages} onClick={() => setPage(current + 1)}><ChevronRight size={16}/></button>
              </div>}
            </footer>
          </section>
          {module === 'lotes' && <section className="panel recent">
            <h2>Actividad reciente</h2>
            <Activity events={recent} code={code} actor={actor} recent/>
            <button className="text-button" onClick={() => navigate('movimientos')}>Ver movimientos <ArrowRight size={18}/></button>
          </section>}
        </div>
      </main>
    </div>
    {login && <Dialog title="Ingresar a EcoRAEE" onClose={() => { setLogin(false); setFormError(''); setError('Inicia sesión para consultar el inventario.'); }} busy={busy}>
      <form onSubmit={authenticate}><div className="form-grid">
        <label className="full">Usuario<input name="username" autoComplete="username" required/></label>
        <label className="full">Contraseña<input name="password" type="password" autoComplete="current-password" required/></label>
      </div>{formError && <p className="error" role="alert">{formError}</p>}
        <footer className="dialog-actions"><button className="primary" disabled={busy}>{busy ? 'Ingresando…' : 'Ingresar'}</button></footer>
      </form>
    </Dialog>}
    {overlay?.kind === 'edit' && <Editor module={module} row={overlay.row} records={data} busy={busy}
      error={formError} close={close} submit={(values) => mutate(overlay.row ? 'PUT' : 'POST', values)}/>}
    {overlay?.kind === 'delete' && <Dialog title={'Eliminar ' + config.single} onClose={close} busy={busy}>
      <p>¿Quieres eliminar este registro?</p>{formError && <p className="error" role="alert">{formError}</p>}
      <footer className="dialog-actions"><button disabled={busy} onClick={close}>Cancelar</button>
        <button className="delete-button" disabled={busy} onClick={() => mutate('DELETE')}>{busy ? 'Eliminando…' : 'Eliminar'}</button>
      </footer>
    </Dialog>}
    {overlay?.kind === 'detail' && <LotDetail row={overlay.row} auth={auth} actor={actor} close={close} initialTab={overlay.initialTab}
      events={data.movimientos.filter((event) => event.lote_id === overlay.row.id).sort(newest)}/>}
  </div>;
}

createRoot(document.getElementById('root')).render(<App/>);
