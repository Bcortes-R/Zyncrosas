import { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Users, Settings, Info, Save, CheckCircle2, Trash2, UserPlus, Clock, BarChart3, Star, MapPin } from 'lucide-react';

const apiUrl = window.location.origin.includes('localhost') ? 'http://127.0.0.1:8000' : '';

// --- 1. DASHBOARD PRINCIPAL (TICKETS ACTIVOS) ---
function Dashboard({ data, reloadData }) {
  const [localStatuses, setLocalStatuses] = useState({});
  const [modalData, setModalData] = useState(null);

  const handleStatusSelect = (ticketId, newStatus) => setLocalStatuses(prev => ({ ...prev, [ticketId]: newStatus }));

  const guardarCambio = async (ticket) => {
    const nuevoEstado = localStatuses[ticket.id];
    if (!nuevoEstado || nuevoEstado === ticket.status) return alert("No hay cambios para guardar");
    let payload = { status: nuevoEstado };
    if (nuevoEstado === 'En espera') {
      const motivo = prompt("Ingrese el motivo de la pausa (El usuario lo recibirá por WhatsApp):");
      if (!motivo) return;
      payload.motivo_espera = motivo;
    }
    try {
      const res = await fetch(`${apiUrl}/api/tickets/${ticket.id}/status`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
      });
      if (res.ok) {
        setLocalStatuses(prev => { const next = {...prev}; delete next[ticket.id]; return next; });
        reloadData();
      }
    } catch (e) { alert("Error al guardar"); }
  };

  const getOpcionesEstado = (estado) => {
    if (estado === 'open') return ['open', 'En proceso'];
    if (estado === 'En proceso') return ['En proceso', 'En espera', 'Solucionado'];
    if (estado === 'En espera') return ['En espera', 'En proceso'];
    return [estado];
  };

  const getCategoriaName = (id) => data.categorias?.find(c => c.id === id)?.name || 'Sin Categoría';
  const getAgenteName = (id) => data.agentes?.find(a => a.id === id)?.name || '⏳ Pendiente (Dispatcher)';

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold text-slate-800 tracking-tight">Monitor de Operaciones</h2>
        <span className="flex items-center gap-2 text-sm font-medium text-green-600 bg-green-50 px-3 py-1 rounded-full">
          <span className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></span> En línea
        </span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider">
              <th className="p-4 font-semibold w-16">ID</th>
              <th className="p-4 font-semibold w-48">Categoría</th>
              <th className="p-4 font-semibold w-48">Agente Asignado</th>
              <th className="p-4 font-semibold w-48">Estado</th>
              <th className="p-4 font-semibold w-32 text-center">Detalles</th>
              <th className="p-4 font-semibold w-32 text-center">Guardar</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.tickets?.map(ticket => {
              const isSolucionado = ticket.status === 'Solucionado';
              const currentVal = localStatuses[ticket.id] || ticket.status;
              return (
                <tr key={ticket.id} className={isSolucionado ? 'bg-slate-50/50 opacity-75' : 'hover:bg-slate-50/50'}>
                  <td className="p-4 text-sm font-medium text-slate-900">#{ticket.id}</td>
                  <td className="p-4 text-sm font-semibold text-slate-700">{getCategoriaName(ticket.category_id)}</td>
                  <td className="p-4 text-sm text-slate-600">{ticket.assigned_agent_id ? getAgenteName(ticket.assigned_agent_id) : '⏳ Pendiente'}</td>
                  <td className="p-4">
                    {isSolucionado ? (
                      <span className="flex items-center gap-1 text-sm font-semibold text-emerald-600 bg-emerald-50 px-3 py-1.5 rounded-lg w-fit"><CheckCircle2 size={16}/> Cerrado</span>
                    ) : (
                      <select value={currentVal} onChange={(e) => handleStatusSelect(ticket.id, e.target.value)} className="w-full text-sm border-slate-200 bg-white rounded-lg p-2 border shadow-sm outline-none focus:border-orange-500">
                        {getOpcionesEstado(ticket.status).map(op => <option key={op} value={op}>{op}</option>)}
                      </select>
                    )}
                  </td>
                  <td className="p-4 text-center"><button onClick={() => setModalData(ticket)} className="text-slate-400 hover:text-orange-500 p-2"><Info size={20}/></button></td>
                  <td className="p-4 text-center">
                    {!isSolucionado && (
                      <button onClick={() => guardarCambio(ticket)} disabled={!localStatuses[ticket.id] || localStatuses[ticket.id] === ticket.status} className="p-2 text-white bg-slate-900 hover:bg-slate-800 disabled:bg-slate-200 disabled:text-slate-400 rounded-lg shadow-sm"><Save size={18}/></button>
                    )}
                  </td>
                </tr>
              )
            })}
            {(!data.tickets || data.tickets.length === 0) && (
              <tr><td colSpan="6" className="p-8 text-center text-sm text-slate-400">No hay tickets activos en este momento.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {/* Modal */}
      {modalData && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-md w-full overflow-hidden">
            <div className="bg-slate-50 border-b border-slate-100 p-6 flex justify-between"><h3 className="font-bold">Detalles #{modalData.id}</h3><button onClick={() => setModalData(null)}>×</button></div>
            <div className="p-6 space-y-4 text-sm">
              <div><strong className="block text-xs text-slate-400">Remitente</strong><span>{modalData.contact_phone}</span></div>
              {modalData.location && <div><strong className="block text-xs text-slate-400">Ubicación</strong><span>{modalData.location}</span></div>}
              <div><strong className="block text-xs text-slate-400">Descripción / Ubicación</strong><span>{modalData.description}</span></div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// --- 2. HISTORIAL Y TRAZABILIDAD DE TICKETS SOLUCIONADOS (NUEVO FASE B) ---
function HistorialManager({ data }) {
  const [filtroAgente, setFiltroAgente] = useState('todos');
  const [modalTicket, setModalTicket] = useState(null);

  const getCategoriaName = (id) => data.categorias?.find(c => c.id === id)?.name || 'Sin Categoría';
  const getAgenteName = (id) => data.agentes?.find(a => a.id === id)?.name || 'Sin Agente';

  const formatearFecha = (iso) => {
    if (!iso) return 'Sin registro';
    const fecha = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
    return fecha.toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
  };

  const formatearMinutos = (min) => {
    if (min === null || min === undefined) return 'N/A';
    if (min < 1) return '< 1 min';
    if (min < 60) return `${min} min`;
    const horas = Math.floor(min / 60);
    const resto = Math.round(min % 60);
    return `${horas}h ${resto}m`;
  };

  const historialFiltrado = (data.historial || []).filter(t => {
    if (filtroAgente === 'todos') return true;
    return String(t.assigned_agent_id) === String(filtroAgente);
  });

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <Clock className="text-orange-500" size={28} />
          <div>
            <h2 className="text-2xl font-bold text-slate-800">Historial y Trazabilidad SLA</h2>
            <p className="text-xs text-slate-500">Auditoría de tickets cerrados, tiempos entre estados y calificación del usuario.</p>
          </div>
        </div>
        <select value={filtroAgente} onChange={e => setFiltroAgente(e.target.value)} className="border border-slate-300 rounded-lg p-2.5 text-sm bg-white outline-none focus:border-orange-500">
          <option value="todos">Todos los Técnicos</option>
          {data.agentes?.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider">
              <th className="p-4 font-semibold">ID</th>
              <th className="p-4 font-semibold">Categoría / Ubicación</th>
              <th className="p-4 font-semibold">Agente</th>
              <th className="p-4 font-semibold text-center">T. Respuesta</th>
              <th className="p-4 font-semibold text-center">T. Solución Total</th>
              <th className="p-4 font-semibold text-center">Encuesta</th>
              <th className="p-4 font-semibold text-center">Trazabilidad</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {historialFiltrado.map(t => (
              <tr key={t.id} className="hover:bg-slate-50/60">
                <td className="p-4 text-sm font-bold text-slate-800">#{t.id}</td>
                <td className="p-4">
                  <span className="text-sm font-semibold text-slate-700 block">{getCategoriaName(t.category_id)}</span>
                  <span className="text-xs text-slate-500 flex items-center gap-1 mt-0.5"><MapPin size={12} className="text-orange-500"/> {t.location}</span>
                </td>
                <td className="p-4 text-sm text-slate-600">{getAgenteName(t.assigned_agent_id)}</td>
                <td className="p-4 text-center">
                  <span className="text-xs font-semibold bg-blue-50 text-blue-700 px-2.5 py-1 rounded-md">
                    {formatearMinutos(t.tiempo_respuesta_min)}
                  </span>
                </td>
                <td className="p-4 text-center">
                  <span className="text-xs font-semibold bg-emerald-50 text-emerald-700 px-2.5 py-1 rounded-md">
                    {formatearMinutos(t.tiempo_solucion_min)}
                  </span>
                </td>
                <td className="p-4 text-center">
                  {t.rating ? (
                    <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-600 bg-amber-50 px-2.5 py-1 rounded-full">
                      <Star size={13} className="fill-amber-400 text-amber-400"/> {t.rating} / 5
                    </span>
                  ) : (
                    <span className="text-xs text-slate-400 italic">Sin responder</span>
                  )}
                </td>
                <td className="p-4 text-center">
                  <button onClick={() => setModalTicket(t)} className="text-xs font-semibold text-orange-600 hover:text-orange-700 bg-orange-50 hover:bg-orange-100 px-3 py-1.5 rounded-lg transition-colors">
                    Ver Tiempos
                  </button>
                </td>
              </tr>
            ))}
            {historialFiltrado.length === 0 && (
              <tr><td colSpan="7" className="p-8 text-center text-sm text-slate-400">Aún no hay tickets solucionados en el historial.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Modal de Línea de Tiempo del Ticket */}
      {modalTicket && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-lg w-full overflow-hidden">
            <div className="bg-slate-900 text-white p-6 flex justify-between items-center">
              <h3 className="font-bold text-lg">Trazabilidad del Ticket #{modalTicket.id}</h3>
              <button onClick={() => setModalTicket(null)} className="text-slate-400 hover:text-white text-xl">×</button>
            </div>
            <div className="p-6 space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-4 bg-slate-50 p-4 rounded-xl border border-slate-100">
                <div><strong className="block text-xs text-slate-400">Categoría</strong><span className="font-semibold text-slate-700">{getCategoriaName(modalTicket.category_id)}</span></div>
                <div><strong className="block text-xs text-slate-400">Ubicación / Salón</strong><span className="font-semibold text-slate-700">{modalTicket.location}</span></div>
                <div><strong className="block text-xs text-slate-400">Agente Responsable</strong><span>{getAgenteName(modalTicket.assigned_agent_id)}</span></div>
                <div><strong className="block text-xs text-slate-400">Contacto WhatsApp</strong><span>{modalTicket.contact_phone}</span></div>
              </div>

              <div>
                <strong className="block text-xs text-slate-400 uppercase mb-1">Reporte del Usuario</strong>
                <p className="p-3 bg-slate-50 rounded-lg text-slate-700 border border-slate-100">{modalTicket.description}</p>
              </div>

              <div className="border-t border-slate-100 pt-4 space-y-2">
                <strong className="block text-xs text-slate-400 uppercase mb-2">Línea de Tiempo entre Estados</strong>
                <div className="flex justify-between py-1.5 border-b border-slate-100">
                  <span className="text-slate-500">1. Creación (Abierto en Bot):</span>
                  <span className="font-semibold text-slate-800">{formatearFecha(modalTicket.created_at)}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-100">
                  <span className="text-slate-500">2. Paso a "En Proceso":</span>
                  <span className="font-semibold text-slate-800">{formatearFecha(modalTicket.started_at)}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-100">
                  <span className="text-slate-500">3. Cierre ("Solucionado"):</span>
                  <span className="font-semibold text-emerald-600">{formatearFecha(modalTicket.resolved_at)}</span>
                </div>
                <div className="flex justify-between pt-2">
                  <span className="font-bold text-slate-700">Tiempo Total de Solución:</span>
                  <span className="font-bold text-orange-600">{formatearMinutos(modalTicket.tiempo_solucion_min)}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// --- 3. MÓDULO DE INDICADORES Y REPORTES BI (NUEVO FASE B) ---
function ReportesManager({ data }) {
  const m = data.metricas || {
    total_tickets: 0, activos: 0, solucionados: 0, csat_promedio: 0,
    total_encuestas: 0, distribucion_estrellas: {}, promedio_solucion_min: 0,
    por_categoria: [], por_ubicacion: []
  };

  const maxCat = m.por_categoria?.length > 0 ? Math.max(...m.por_categoria.map(c => c.total)) : 1;

  return (
    <div className="space-y-6">
      {/* Tarjetas de KPIs Superiores */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Total Tickets</span>
          <p className="text-3xl font-extrabold text-slate-800 mt-2">{m.total_tickets}</p>
          <span className="text-xs text-slate-500 mt-1 block">{m.activos} activos · {m.solucionados} cerrados</span>
        </div>

        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Tiempo Promedio SLA</span>
          <p className="text-3xl font-extrabold text-blue-600 mt-2">{m.promedio_solucion_min} <span className="text-lg font-normal">min</span></p>
          <span className="text-xs text-slate-500 mt-1 block">Desde apertura hasta solución</span>
        </div>

        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Satisfacción (CSAT)</span>
          <div className="flex items-center gap-2 mt-2">
            <p className="text-3xl font-extrabold text-amber-500">{m.csat_promedio}</p>
            <Star className="fill-amber-400 text-amber-400" size={26} />
          </div>
          <span className="text-xs text-slate-500 mt-1 block">Basado en {m.total_encuestas} encuestas</span>
        </div>

        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Tasa de Resolución</span>
          <p className="text-3xl font-extrabold text-emerald-600 mt-2">
            {m.total_tickets > 0 ? Math.round((m.solucionados / m.total_tickets) * 100) : 0}%
          </p>
          <span className="text-xs text-slate-500 mt-1 block">Efectividad operativa</span>
        </div>
      </div>

      {/* Gráficas de Categorías y Satisfacción */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <div className="flex items-center gap-2 mb-4 border-b border-slate-100 pb-3">
            <BarChart3 className="text-orange-500" size={22} />
            <h3 className="font-bold text-slate-800">Incidencias por Categoría</h3>
          </div>
          <div className="space-y-4">
            {m.por_categoria?.map((cat, idx) => (
              <div key={idx}>
                <div className="flex justify-between text-sm font-medium text-slate-700 mb-1">
                  <span>{cat.name}</span>
                  <span className="font-bold">{cat.total} reportes</span>
                </div>
                <div className="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
                  <div className="bg-orange-500 h-2.5 rounded-full" style={{ width: `${(cat.total / maxCat) * 100}%` }}></div>
                </div>
              </div>
            ))}
            {(!m.por_categoria || m.por_categoria.length === 0) && (
              <p className="text-sm text-slate-400 py-4 text-center">Sin datos de categorías aún.</p>
            )}
          </div>
        </div>

        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <div className="flex items-center gap-2 mb-4 border-b border-slate-100 pb-3">
            <Star className="text-amber-500" size={22} />
            <h3 className="font-bold text-slate-800">Distribución de Encuestas (WhatsApp)</h3>
          </div>
          <div className="space-y-3">
            {[5, 4, 3, 2, 1].map(star => {
              const count = m.distribucion_estrellas?.[String(star)] || 0;
              const pct = m.total_encuestas > 0 ? Math.round((count / m.total_encuestas) * 100) : 0;
              return (
                <div key={star} className="flex items-center gap-3 text-sm">
                  <span className="w-16 font-semibold text-slate-700 flex items-center gap-1">{star} <Star size={14} className="fill-amber-400 text-amber-400"/></span>
                  <div className="flex-1 bg-slate-100 h-2.5 rounded-full overflow-hidden">
                    <div className="bg-amber-400 h-2.5 rounded-full" style={{ width: `${pct}%` }}></div>
                  </div>
                  <span className="w-20 text-right text-xs text-slate-500 font-medium">{count} ({pct}%)</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Tabla de Ubicaciones con más Fallas */}
      <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
        <div className="flex items-center gap-2 mb-4 border-b border-slate-100 pb-3">
          <MapPin className="text-orange-500" size={22} />
          <div>
            <h3 className="font-bold text-slate-800">Ranking de Ubicaciones / Salones con Más Fallas</h3>
            <p className="text-xs text-slate-500">Identifica qué salones o áreas presentan mayor recurrencia y su tipo de falla principal.</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider">
                <th className="p-3.5 font-semibold">Ubicación / Salón / Área</th>
                <th className="p-3.5 font-semibold">Falla Más Frecuente en el Área</th>
                <th className="p-3.5 font-semibold text-center">Total Reportes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {m.por_ubicacion?.map((loc, i) => (
                <tr key={i} className="hover:bg-slate-50/60">
                  <td className="p-3.5 text-sm font-bold text-slate-800">{loc.location}</td>
                  <td className="p-3.5 text-sm">
                    <span className="bg-orange-50 text-orange-700 font-semibold px-2.5 py-1 rounded-md text-xs">
                      {loc.falla_principal}
                    </span>
                  </td>
                  <td className="p-3.5 text-sm font-bold text-center text-slate-900">{loc.total}</td>
                </tr>
              ))}
              {(!m.por_ubicacion || m.por_ubicacion.length === 0) && (
                <tr><td colSpan="3" className="p-6 text-center text-sm text-slate-400">No hay ubicaciones registradas aún.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// --- 4. MODULO GESTOR DE USUARIOS (CON EDICIÓN, ESPECIALIDADES Y SUSPENSIÓN) ---
function UsuariosManager({ data, reloadData }) {
  const [editingId, setEditingId] = useState(null);
  const [nombre, setNombre] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [asignaciones, setAsignaciones] = useState([]);

  const toggleCategoria = (catId) => {
    if (asignaciones.find(a => a.category_id === catId)) {
      setAsignaciones(asignaciones.filter(a => a.category_id !== catId));
    } else {
      setAsignaciones([...asignaciones, { category_id: catId, prioridad: 1, max_tickets: 5 }]);
    }
  };

  const updatePrioridad = (catId, prio) => {
    setAsignaciones(asignaciones.map(a => a.category_id === catId ? { ...a, prioridad: parseInt(prio) } : a));
  };

  const cargarParaEditar = (agente) => {
    setEditingId(agente.id);
    setNombre(agente.name);
    setEmail(agente.email);
    setPassword('');
    setAsignaciones(agente.categories || []);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const cancelarEdicion = () => {
    setEditingId(null);
    setNombre('');
    setEmail('');
    setPassword('');
    setAsignaciones([]);
  };

  const guardarAgente = async () => {
    if (!nombre || !email || (!editingId && !password) || asignaciones.length === 0) {
      return alert("Llena los campos y asigna al menos 1 categoría.");
    }
    const payload = { name: nombre, email, password, tenant_id: 1, categories: asignaciones };
    const url = editingId ? `${apiUrl}/api/admin/agents/${editingId}` : `${apiUrl}/api/admin/agents`;
    const method = editingId ? 'PUT' : 'POST';

    const res = await fetch(url, {
      method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
    });

    if (res.ok) {
      alert(editingId ? "Agente actualizado exitosamente" : "Agente creado exitosamente en el sistema de asignación");
      cancelarEdicion();
      reloadData();
    } else { alert("Error al guardar agente"); }
  };

  const cambiarEstadoAgente = async (id) => {
    await fetch(`${apiUrl}/api/admin/agents/${id}/toggle`, { method: 'PUT' });
    reloadData();
  };

  const eliminarAgente = async (id) => {
    if(!window.confirm("¿Seguro que deseas eliminar este técnico? Se borrarán sus reglas de asignación.")) return;
    await fetch(`${apiUrl}/api/admin/agents/${id}`, { method: 'DELETE' }); 
    reloadData();
  };

  const getNombreCategoria = (catId) => data.categorias?.find(c => c.id === catId)?.name || 'Categoría';

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 max-w-5xl mx-auto">
      <div className="flex justify-between items-center mb-8 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <UserPlus className="text-orange-500" size={28} />
          <h2 className="text-2xl font-bold text-slate-800">
            {editingId ? `Editando Técnico: ${nombre}` : 'Alta de Agentes y Reglas de Asignación'}
          </h2>
        </div>
        {editingId && (
          <button onClick={cancelarEdicion} className="text-sm font-medium text-slate-500 hover:text-slate-800 underline">
            Cancelar edición
          </button>
        )}
      </div>

      <div className="flex gap-8 mb-12">
        <div className="flex-1 space-y-4">
          <h3 className="font-semibold text-slate-700">Datos del Técnico</h3>
          <input type="text" placeholder="Nombre completo" value={nombre} onChange={e=>setNombre(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 outline-none focus:border-orange-500" />
          <input type="email" placeholder="Correo electrónico" value={email} onChange={e=>setEmail(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 outline-none focus:border-orange-500" />
          <input type="password" placeholder={editingId ? "Nueva contraseña (opcional)" : "Contraseña temporal"} value={password} onChange={e=>setPassword(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 outline-none focus:border-orange-500" />
        </div>

        <div className="flex-1 bg-slate-50 p-6 rounded-xl border border-slate-100">
          <h3 className="font-semibold text-slate-700 mb-2">Especialidad (Algoritmo Dispatch)</h3>
          <p className="text-xs text-slate-500 mb-4">Selecciona las categorías y el nivel de prioridad (1 = Principal, 3 = Respaldo).</p>
          
          <div className="space-y-2 mb-6 max-h-48 overflow-y-auto pr-2">
            {data.categorias?.map(cat => {
              const asignado = asignaciones.find(a => a.category_id === cat.id);
              return (
                <div key={cat.id} className="flex justify-between items-center p-3 bg-white border border-slate-200 rounded-lg">
                  <label className="flex items-center gap-2 cursor-pointer font-medium text-slate-700 text-sm">
                    <input type="checkbox" checked={!!asignado} onChange={() => toggleCategoria(cat.id)} className="w-4 h-4 text-orange-500" />
                    {cat.name}
                  </label>
                  {asignado && (
                    <select value={asignado.prioridad} onChange={e => updatePrioridad(cat.id, e.target.value)} className="border border-slate-300 rounded text-xs p-1 outline-none">
                      <option value="1">Nivel 1</option>
                      <option value="2">Nivel 2</option>
                      <option value="3">Nivel 3</option>
                    </select>
                  )}
                </div>
              )
            })}
          </div>
          <button onClick={guardarAgente} className="w-full bg-slate-900 hover:bg-slate-800 text-white font-medium py-3 rounded-lg shadow-sm">
            {editingId ? 'Guardar Cambios del Técnico' : 'Guardar y Habilitar Técnico'}
          </button>
        </div>
      </div>

      {/* SECCIÓN: LISTA DE TÉCNICOS CON ESPECIALIDADES, EDICIÓN Y SUSPENSIÓN */}
      <div className="border-t border-slate-100 pt-8">
        <h3 className="text-lg font-bold text-slate-800 mb-4">Técnicos Registrados</h3>
        <div className="grid grid-cols-2 gap-4">
          {data.agentes?.map(ag => (
            <div key={ag.id} className={`p-4 border rounded-xl transition-all ${ag.is_active !== false ? 'bg-slate-50 border-slate-200' : 'bg-slate-100 border-slate-200 opacity-60'}`}>
              <div className="flex justify-between items-start mb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-700">{ag.name}</span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${ag.is_active !== false ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'}`}>
                      {ag.is_active !== false ? 'Activo' : 'Suspendido'}
                    </span>
                  </div>
                  <span className="text-xs text-slate-500">{ag.email}</span>
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5 mb-4">
                {ag.categories?.length > 0 ? ag.categories.map(c => (
                  <span key={c.category_id} className="text-xs bg-white border border-slate-200 text-slate-700 px-2 py-1 rounded-md font-medium">
                    {getNombreCategoria(c.category_id)} <strong className="text-orange-500">N{c.prioridad}</strong>
                  </span>
                )) : (
                  <span className="text-xs text-slate-400 italic">Sin categorías asignadas</span>
                )}
              </div>

              <div className="flex gap-2">
                <button onClick={() => cargarParaEditar(ag)} className="flex-1 px-3 py-1.5 bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 rounded-lg text-xs font-medium transition-colors">
                  Editar
                </button>
                <button onClick={() => cambiarEstadoAgente(ag.id)} className={`flex-1 px-3 py-1.5 border rounded-lg text-xs font-medium transition-colors ${ag.is_active !== false ? 'bg-amber-50 border-amber-200 text-amber-700 hover:bg-amber-100' : 'bg-emerald-50 border-emerald-200 text-emerald-700 hover:bg-emerald-100'}`}>
                  {ag.is_active !== false ? 'Suspender' : 'Habilitar'}
                </button>
                <button onClick={() => eliminarAgente(ag.id)} className="px-3 py-1.5 bg-white border border-red-200 text-red-500 hover:bg-red-50 rounded-lg text-xs font-medium transition-colors">
                  Eliminar
                </button>
              </div>
            </div>
          ))}
          {data.agentes?.length === 0 && <p className="text-sm text-slate-500 col-span-2">No hay técnicos registrados en el sistema.</p>}
        </div>
      </div>
    </div>
  );
}

// --- 5. GESTOR DE CATEGORÍAS ---
function ConfiguracionManager({ data, reloadData }) {
  const [nuevaCat, setNuevaCat] = useState('');
  const crearCategoria = async () => {
    if(!nuevaCat) return;
    await fetch(`${apiUrl}/api/admin/categories`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ name: nuevaCat, tenant_id: 1 }) });
    setNuevaCat(''); reloadData();
  };
  const eliminarCategoria = async (id) => {
    if(!window.confirm("¿Seguro que deseas eliminar esta categoría?")) return;
    await fetch(`${apiUrl}/api/admin/categories/${id}`, { method: 'DELETE' }); reloadData();
  };
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 max-w-2xl mx-auto">
      <div className="flex items-center gap-3 mb-8 border-b border-slate-100 pb-4"><Settings className="text-orange-500" size={28} /><h2 className="text-2xl font-bold text-slate-800">Categorías de Soporte</h2></div>
      <div className="flex gap-4 mb-8">
        <input type="text" value={nuevaCat} onChange={e => setNuevaCat(e.target.value)} placeholder="Ej: Redes y Firewall" className="flex-1 border border-slate-300 rounded-lg p-3 outline-none" />
        <button onClick={crearCategoria} className="bg-slate-900 text-white px-6 py-3 rounded-lg">Agregar</button>
      </div>
      <div className="space-y-3">
        {data.categorias?.map(cat => (
          <div key={cat.id} className="flex justify-between items-center p-4 bg-slate-50 border rounded-xl">
            <span className="font-semibold text-slate-700">{cat.name}</span>
            <button onClick={() => eliminarCategoria(cat.id)} className="text-red-400 hover:text-red-600 p-2"><Trash2 size={18} /></button>
          </div>
        ))}
      </div>
    </div>
  );
}

// --- 6. LAYOUT Y RUTAS (SPA) ---
function AppLayout() {
  const location = useLocation();
  const [data, setData] = useState({ tickets: [], historial: [], metricas: {}, categorias: [], agentes: [] });

  const cargarDatos = () => {
    fetch(`${apiUrl}/api/admin/dashboard`).then(res => res.json()).then(json => setData(json)).catch(e => console.log(e));
  };

  useEffect(() => { cargarDatos(); const id = setInterval(cargarDatos, 3000); return () => clearInterval(id); }, []);

  const navItems = [
    { path: "/", name: "Monitor de Tickets", icon: <LayoutDashboard size={20} /> },
    { path: "/historial", name: "Historial SLA", icon: <Clock size={20} /> },
    { path: "/reportes", name: "Indicadores BI", icon: <BarChart3 size={20} /> },
    { path: "/agentes", name: "Agentes y Reglas", icon: <Users size={20} /> },
    { path: "/config", name: "Categorías", icon: <Settings size={20} /> }
  ];

  return (
    <div className="flex h-screen bg-slate-50 font-sans">
      <aside className="w-64 bg-slate-900 text-white flex flex-col shadow-xl z-10">
        <div className="p-8 pb-6 border-b border-slate-800 flex items-center gap-3">
          <div className="w-8 h-8 bg-gradient-to-br from-orange-400 to-orange-600 rounded-lg flex items-center justify-center text-xl">🦊</div>
          <div><h1 className="text-2xl font-bold tracking-tight">Zyncro</h1><p className="text-[10px] text-slate-400 uppercase tracking-widest mt-1">Liceo de Colombia</p></div>
        </div>
        <nav className="flex-1 px-4 py-6 space-y-2">
          {navItems.map(item => (
            <Link key={item.path} to={item.path} className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all ${location.pathname === item.path ? 'bg-orange-500 text-white font-medium' : 'text-slate-400 hover:bg-slate-800'}`}>
              {item.icon} {item.name}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard data={data} reloadData={cargarDatos} />} />
            <Route path="/historial" element={<HistorialManager data={data} />} />
            <Route path="/reportes" element={<ReportesManager data={data} />} />
            <Route path="/agentes" element={<UsuariosManager data={data} reloadData={cargarDatos} />} />
            <Route path="/config" element={<ConfiguracionManager data={data} reloadData={cargarDatos} />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

export default function App() { return <Router><AppLayout /></Router>; }