import { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation, Navigate } from 'react-router-dom';
import {
  LayoutDashboard, Users, Settings, Info, Save, CheckCircle2,
  Trash2, UserPlus, Clock, BarChart3, Star, MapPin, LogOut,
  Lock, Palette, ShieldCheck, Filter, Send, MessageSquare
} from 'lucide-react';

const apiUrl = window.location.origin.includes('localhost') ? 'http://127.0.0.1:8000' : '';

// --- 0. PANTALLA DE LOGIN POR ROLES (NUEVO FASE C) ---
function LoginScreen({ onLogin, tenant }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const brandColor = tenant?.primary_color || '#f97316';
  const tenantName = tenant?.name || 'Liceo de Colombia';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await fetch(`${apiUrl}/api/admin/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      });
      const data = await res.json();
      if (res.ok) {
        onLogin(data);
      } else {
        setError(data.detail || 'Credenciales inválidas');
      }
    } catch (err) {
      setError('Error de conexión con el servidor');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-900 flex items-center justify-center p-4 font-sans">
      <div className="bg-white rounded-3xl shadow-2xl max-w-md w-full overflow-hidden border border-slate-100">
        <div className="p-8 text-white text-center" style={{ backgroundColor: brandColor }}>
          <div className="w-16 h-16 bg-white/20 backdrop-blur-sm rounded-2xl flex items-center justify-center text-3xl mx-auto mb-3 shadow-inner">
            🦊
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight">Zyncro HelpDesk</h1>
          <p className="text-xs uppercase tracking-widest opacity-90 mt-1 font-semibold">{tenantName}</p>
        </div>

        <form onSubmit={handleSubmit} className="p-8 space-y-5">
          <div className="text-center mb-2">
            <h2 className="text-lg font-bold text-slate-800">Ingreso a la Plataforma</h2>
            <p className="text-xs text-slate-500">Accede con tu cuenta de Administrador o Agente Técnico</p>
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 text-red-600 text-xs font-semibold p-3 rounded-xl text-center">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-600 uppercase mb-1.5">Correo Electrónico</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="ejemplo@lcb.edu.co"
              className="w-full border border-slate-300 rounded-xl p-3 text-sm outline-none focus:ring-2"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-600 uppercase mb-1.5">Contraseña</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full border border-slate-300 rounded-xl p-3 text-sm outline-none focus:ring-2"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            style={{ backgroundColor: brandColor }}
            className="w-full text-white font-bold py-3.5 rounded-xl shadow-md hover:opacity-95 transition-all text-sm flex items-center justify-center gap-2"
          >
            <Lock size={16} />
            {loading ? 'Verificando acceso...' : 'Iniciar Sesión'}
          </button>

          <div className="pt-3 border-t border-slate-100 text-center">
            <p className="text-[11px] text-slate-400">
              Acceso Admin inicial: <strong>admin@lcb.edu.co</strong> / <strong>admin123</strong>
            </p>
          </div>
        </form>
      </div>
    </div>
  );
}

// --- 1. DASHBOARD PRINCIPAL (TICKETS ACTIVOS + NOTA DE CIERRE + MENSAJE UNIDIRECCIONAL) ---
function Dashboard({ data, reloadData, currentUser, brandColor }) {
  const [localStatuses, setLocalStatuses] = useState({});
  const [modalTicketId, setModalTicketId] = useState(null);
  const [filtroEstado, setFiltroEstado] = useState('todos');
  const [filtroAgenteAdmin, setFiltroAgenteAdmin] = useState('todos');

  // Estados para mensaje unidireccional por WhatsApp
  const [nuevoMensaje, setNuevoMensaje] = useState('');
  const [enviandoMensaje, setEnviandoMensaje] = useState(false);
  const [feedbackMensaje, setFeedbackMensaje] = useState('');

  // Estados para modal de nota de cierre al marcar "Solucionado"
  const [cierreModalTicket, setCierreModalTicket] = useState(null);
  const [notaSolucion, setNotaSolucion] = useState('');
  const [guardandoCierre, setGuardandoCierre] = useState(false);

  const isAdmin = currentUser?.role === 'admin';
  const modalData = (data.tickets || []).find(t => t.id === modalTicketId) || null;

  const formatearFecha = (iso) => {
    if (!iso) return '';
    const fecha = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
    return fecha.toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
  };

  const handleStatusSelect = (ticketId, newStatus) => setLocalStatuses(prev => ({ ...prev, [ticketId]: newStatus }));

  const ejecutarCambioEstado = async (ticketId, payload) => {
    try {
      const res = await fetch(`${apiUrl}/api/tickets/${ticketId}/status`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        setLocalStatuses(prev => { const next = { ...prev }; delete next[ticketId]; return next; });
        reloadData();
        return true;
      }
      alert("Error al guardar el cambio de estado");
      return false;
    } catch (e) {
      alert("Error de conexión al guardar");
      return false;
    }
  };

  const guardarCambio = async (ticket) => {
    const nuevoEstado = localStatuses[ticket.id];
    if (!nuevoEstado || nuevoEstado === ticket.status) return alert("No hay cambios para guardar");

    if (nuevoEstado === 'Solucionado') {
      setNotaSolucion('');
      setCierreModalTicket(ticket);
      return;
    }

    let payload = { status: nuevoEstado };
    if (nuevoEstado === 'En espera') {
      const motivo = prompt("Ingrese el motivo de la pausa (El usuario lo recibirá por WhatsApp):");
      if (!motivo) return;
      payload.motivo_espera = motivo;
    }
    await ejecutarCambioEstado(ticket.id, payload);
  };

  const confirmarSolucion = async () => {
    if (!cierreModalTicket) return;
    setGuardandoCierre(true);
    const ok = await ejecutarCambioEstado(cierreModalTicket.id, {
      status: 'Solucionado',
      nota_solucion: notaSolucion.trim() || null
    });
    setGuardandoCierre(false);
    if (ok) {
      setCierreModalTicket(null);
      setNotaSolucion('');
    }
  };

  const enviarMensajeWhatsApp = async (e) => {
    e.preventDefault();
    if (!modalData || !nuevoMensaje.trim()) return;
    setEnviandoMensaje(true);
    setFeedbackMensaje('');
    try {
      const res = await fetch(`${apiUrl}/api/tickets/${modalData.id}/message`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: nuevoMensaje.trim(),
          sender_name: currentUser?.name || 'Soporte Técnico'
        })
      });
      if (res.ok) {
        setNuevoMensaje('');
        setFeedbackMensaje('Mensaje enviado al WhatsApp del usuario.');
        reloadData();
      } else {
        const err = await res.json();
        setFeedbackMensaje(err.detail || 'Error al enviar el mensaje.');
      }
    } catch (err) {
      setFeedbackMensaje('Error de conexión con el servidor.');
    } finally {
      setEnviandoMensaje(false);
    }
  };

  const getOpcionesEstado = (estado) => {
    if (estado === 'open') return ['open', 'En proceso'];
    if (estado === 'En proceso') return ['En proceso', 'En espera', 'Solucionado'];
    if (estado === 'En espera') return ['En espera', 'En proceso'];
    return [estado];
  };

  const getCategoriaName = (id) => data.categorias?.find(c => c.id === id)?.name || 'Sin Categoría';
  const getAgenteName = (id) => data.agentes?.find(a => a.id === id)?.name || '⏳ Pendiente (Dispatcher)';

  const ticketsBase = (data.tickets || []).filter(t => {
    if (!isAdmin) return String(t.assigned_agent_id) === String(currentUser.id);
    if (filtroAgenteAdmin !== 'todos' && String(t.assigned_agent_id) !== String(filtroAgenteAdmin)) return false;
    return true;
  });

  const ticketsVisibles = ticketsBase.filter(t => {
    if (filtroEstado === 'todos') return true;
    return t.status === filtroEstado;
  });

  const countOpen = ticketsBase.filter(t => t.status === 'open').length;
  const countProceso = ticketsBase.filter(t => t.status === 'En proceso').length;
  const countEspera = ticketsBase.filter(t => t.status === 'En espera').length;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-bold uppercase text-slate-400">Total En Bandeja</span>
          <p className="text-2xl font-extrabold text-slate-800 mt-1">{ticketsBase.length}</p>
        </div>
        <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-bold uppercase text-blue-500">Nuevos (Open)</span>
          <p className="text-2xl font-extrabold text-blue-600 mt-1">{countOpen}</p>
        </div>
        <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-bold uppercase text-orange-500">En Proceso</span>
          <p className="text-2xl font-extrabold text-orange-600 mt-1">{countProceso}</p>
        </div>
        <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-100">
          <span className="text-xs font-bold uppercase text-amber-500">En Espera</span>
          <p className="text-2xl font-extrabold text-amber-600 mt-1">{countEspera}</p>
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
        <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6">
          <div>
            <h2 className="text-2xl font-bold text-slate-800 tracking-tight">
              {isAdmin ? 'Monitor Global de Operaciones' : `Mis Tickets Asignados (${currentUser.name})`}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              {isAdmin ? 'Supervisión y auditoría en tiempo real de todos los técnicos.' : 'Gestiona el estado de tus casos y envía mensajes o credenciales por WhatsApp.'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {isAdmin && (
              <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5">
                <Filter size={14} className="text-slate-400" />
                <select value={filtroAgenteAdmin} onChange={e => setFiltroAgenteAdmin(e.target.value)} className="text-xs bg-transparent font-medium text-slate-700 outline-none">
                  <option value="todos">Todos los Agentes</option>
                  {data.agentes?.filter(a => a.role === 'agent').map(a => (
                    <option key={a.id} value={a.id}>{a.name}</option>
                  ))}
                </select>
              </div>
            )}

            <select value={filtroEstado} onChange={e => setFiltroEstado(e.target.value)} className="text-xs border border-slate-200 bg-slate-50 font-medium text-slate-700 rounded-xl px-3 py-2 outline-none">
              <option value="todos">Todos los Estados</option>
              <option value="open">Nuevos (open)</option>
              <option value="En proceso">En proceso</option>
              <option value="En espera">En espera</option>
            </select>

            <span className="flex items-center gap-2 text-xs font-semibold text-emerald-600 bg-emerald-50 px-3 py-1.5 rounded-full">
              <span className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse"></span> Tiempo Real
            </span>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider">
                <th className="p-4 font-semibold w-16">ID</th>
                <th className="p-4 font-semibold w-56">Categoría / Ubicación</th>
                <th className="p-4 font-semibold w-48">Agente Asignado</th>
                <th className="p-4 font-semibold w-48">Estado</th>
                <th className="p-4 font-semibold w-36 text-center">Detalles / Msg</th>
                <th className="p-4 font-semibold w-28 text-center">Guardar</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ticketsVisibles.map(ticket => {
                const isSolucionado = ticket.status === 'Solucionado';
                const currentVal = localStatuses[ticket.id] || ticket.status;
                const cantMensajes = ticket.agent_messages?.length || 0;
                return (
                  <tr key={ticket.id} className={isSolucionado ? 'bg-slate-50/50 opacity-75' : 'hover:bg-slate-50/50'}>
                    <td className="p-4 text-sm font-bold text-slate-900">#{ticket.id}</td>
                    <td className="p-4">
                      <span className="text-sm font-semibold text-slate-700 block">{getCategoriaName(ticket.category_id)}</span>
                      <span className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <MapPin size={12} style={{ color: brandColor }} /> {ticket.location || 'General'}
                      </span>
                    </td>
                    <td className="p-4 text-sm text-slate-600">{ticket.assigned_agent_id ? getAgenteName(ticket.assigned_agent_id) : '⏳ En Cola'}</td>
                    <td className="p-4">
                      {isSolucionado ? (
                        <span className="flex items-center gap-1 text-sm font-semibold text-emerald-600 bg-emerald-50 px-3 py-1.5 rounded-lg w-fit"><CheckCircle2 size={16}/> Cerrado</span>
                      ) : (
                        <select value={currentVal} onChange={(e) => handleStatusSelect(ticket.id, e.target.value)} className="w-full text-sm border-slate-200 bg-white rounded-lg p-2 border shadow-sm outline-none">
                          {getOpcionesEstado(ticket.status).map(op => <option key={op} value={op}>{op}</option>)}
                        </select>
                      )}
                    </td>
                    <td className="p-4 text-center">
                      <button
                        onClick={() => { setModalTicketId(ticket.id); setFeedbackMensaje(''); setNuevoMensaje(''); }}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 px-3 py-2 rounded-lg transition-colors"
                      >
                        <MessageSquare size={15} style={{ color: brandColor }} />
                        <span>Ver</span>
                        {cantMensajes > 0 && (
                          <span className="bg-slate-800 text-white text-[10px] px-1.5 py-0.5 rounded-full">{cantMensajes}</span>
                        )}
                      </button>
                    </td>
                    <td className="p-4 text-center">
                      {!isSolucionado && (
                        <button
                          onClick={() => guardarCambio(ticket)}
                          disabled={!localStatuses[ticket.id] || localStatuses[ticket.id] === ticket.status}
                          style={{ backgroundColor: (!localStatuses[ticket.id] || localStatuses[ticket.id] === ticket.status) ? undefined : brandColor }}
                          className="p-2 text-white bg-slate-900 disabled:bg-slate-200 disabled:text-slate-400 rounded-lg shadow-sm transition-all"
                        >
                          <Save size={18}/>
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
              {ticketsVisibles.length === 0 && (
                <tr><td colSpan="6" className="p-8 text-center text-sm text-slate-400">No hay tickets activos para mostrar en esta vista.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Modal de Detalles + Envío de Mensaje Unidireccional por WhatsApp */}
        {modalData && (
          <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden max-h-[90vh] flex flex-col">
              <div className="bg-slate-900 text-white p-6 flex justify-between items-center">
                <div>
                  <h3 className="font-bold text-lg">Ticket #{modalData.id} — {getCategoriaName(modalData.category_id)}</h3>
                  <p className="text-xs text-slate-400 mt-0.5">WhatsApp: {modalData.contact_phone} · Ubicación: {modalData.location || 'General'}</p>
                </div>
                <button onClick={() => setModalTicketId(null)} className="text-slate-400 hover:text-white text-2xl leading-none">×</button>
              </div>

              <div className="p-6 space-y-5 text-sm overflow-y-auto">
                <div>
                  <strong className="block text-xs text-slate-400 uppercase mb-1">Descripción del Reporte</strong>
                  <p className="p-3.5 bg-slate-50 rounded-xl border border-slate-100 text-slate-700">{modalData.description}</p>
                </div>

                {/* Historial de Mensajes Enviados por el Equipo */}
                {modalData.agent_messages?.length > 0 && (
                  <div>
                    <strong className="block text-xs text-slate-400 uppercase mb-2">Mensajes Enviados por WhatsApp</strong>
                    <div className="space-y-2 max-h-40 overflow-y-auto pr-1">
                      {modalData.agent_messages.map((m, idx) => (
                        <div key={idx} className="p-3 bg-emerald-50/70 border border-emerald-100 rounded-xl">
                          <div className="flex justify-between items-center text-[11px] text-emerald-700 font-semibold mb-1">
                            <span>{m.sender}</span>
                            <span className="font-normal text-slate-400">{formatearFecha(m.sent_at)}</span>
                          </div>
                          <p className="text-xs text-slate-700 whitespace-pre-wrap">{m.text}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Formulario de Mensaje Unidireccional */}
                <form onSubmit={enviarMensajeWhatsApp} className="border-t border-slate-100 pt-4 space-y-3">
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">
                      Enviar Mensaje / Credenciales al Usuario (WhatsApp)
                    </label>
                    <p className="text-[11px] text-slate-400 mb-2">
                      Envío unidireccional directo al WhatsApp del solicitante sin cerrar aún el ticket.
                    </p>
                    <textarea
                      rows="3"
                      value={nuevoMensaje}
                      onChange={e => setNuevoMensaje(e.target.value)}
                      placeholder="Ej: Hola, ya restablecimos tu clave temporal de Office 365: Lcb2026*. Por favor prueba e infórmanos."
                      className="w-full border border-slate-300 rounded-xl p-3 text-xs outline-none focus:border-slate-500 resize-none"
                    />
                  </div>

                  {feedbackMensaje && (
                    <p className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-3 py-2 rounded-lg">
                      {feedbackMensaje}
                    </p>
                  )}

                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setModalTicketId(null)}
                      className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
                    >
                      Cerrar
                    </button>
                    <button
                      type="submit"
                      disabled={enviandoMensaje || !nuevoMensaje.trim()}
                      style={{ backgroundColor: brandColor }}
                      className="inline-flex items-center gap-2 px-4 py-2 text-xs font-bold text-white rounded-xl shadow-sm hover:opacity-95 disabled:opacity-40 transition-all"
                    >
                      <Send size={14} />
                      {enviandoMensaje ? 'Enviando...' : 'Enviar por WhatsApp'}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        )}

        {/* Modal de Nota de Solución al Cerrar Ticket */}
        {cierreModalTicket && (
          <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full overflow-hidden">
              <div className="p-6 text-white flex justify-between items-center" style={{ backgroundColor: brandColor }}>
                <div>
                  <h3 className="font-bold text-lg">Solucionar Ticket #{cierreModalTicket.id}</h3>
                  <p className="text-xs opacity-90">{getCategoriaName(cierreModalTicket.category_id)}</p>
                </div>
                <button onClick={() => setCierreModalTicket(null)} className="text-white/80 hover:text-white text-2xl leading-none">×</button>
              </div>

              <div className="p-6 space-y-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
                    Nota de Solución / Mensaje Final (Opcional)
                  </label>
                  <p className="text-xs text-slate-500 mb-2">
                    Este texto se enviará al WhatsApp del usuario junto con la encuesta de satisfacción y quedará registrado en el historial y Excel.
                  </p>
                  <textarea
                    rows="4"
                    value={notaSolucion}
                    onChange={e => setNotaSolucion(e.target.value)}
                    placeholder="Ej: Se restableció la contraseña de Phidias y se verificó el acceso desde el aula 204."
                    className="w-full border border-slate-300 rounded-xl p-3 text-sm outline-none focus:border-slate-500 resize-none"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setCierreModalTicket(null)}
                    disabled={guardandoCierre}
                    className="px-4 py-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
                  >
                    Cancelar
                  </button>
                  <button
                    type="button"
                    onClick={confirmarSolucion}
                    disabled={guardandoCierre}
                    style={{ backgroundColor: brandColor }}
                    className="inline-flex items-center gap-2 px-5 py-2.5 text-xs font-bold text-white rounded-xl shadow-sm hover:opacity-95 disabled:opacity-50"
                  >
                    <CheckCircle2 size={15} />
                    {guardandoCierre ? 'Cerrando...' : 'Cerrar y Enviar por WhatsApp'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// --- 2. HISTORIAL Y TRAZABILIDAD DE TICKETS SOLUCIONADOS ---
function HistorialManager({ data, currentUser, brandColor }) {
  const isAdmin = currentUser?.role === 'admin';
  const [filtroAgente, setFiltroAgente] = useState(isAdmin ? 'todos' : String(currentUser?.id));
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
    if (!isAdmin) return String(t.assigned_agent_id) === String(currentUser?.id);
    if (filtroAgente === 'todos') return true;
    return String(t.assigned_agent_id) === String(filtroAgente);
  });

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <Clock style={{ color: brandColor }} size={28} />
          <div>
            <h2 className="text-2xl font-bold text-slate-800">
              {isAdmin ? 'Historial Global y Auditoría SLA' : 'Mi Historial de Tickets Solucionados'}
            </h2>
            <p className="text-xs text-slate-500">Trazabilidad de tiempos entre estados, nota de cierre y calificación enviada por el usuario.</p>
          </div>
        </div>
        {isAdmin && (
          <select value={filtroAgente} onChange={e => setFiltroAgente(e.target.value)} className="border border-slate-300 rounded-lg p-2.5 text-sm bg-white outline-none">
            <option value="todos">Todos los Técnicos</option>
            {data.agentes?.filter(a => a.role === 'agent').map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        )}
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
                  <span className="text-xs text-slate-500 flex items-center gap-1 mt-0.5"><MapPin size={12} style={{ color: brandColor }}/> {t.location}</span>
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
                  <button
                    onClick={() => setModalTicket(t)}
                    style={{ color: brandColor }}
                    className="text-xs font-bold bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded-lg transition-colors"
                  >
                    Ver Tiempos
                  </button>
                </td>
              </tr>
            ))}
            {historialFiltrado.length === 0 && (
              <tr><td colSpan="7" className="p-8 text-center text-sm text-slate-400">Aún no hay tickets solucionados en este historial.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Modal de Línea de Tiempo y Notas del Ticket */}
      {modalTicket && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-lg w-full overflow-hidden max-h-[90vh] flex flex-col">
            <div className="bg-slate-900 text-white p-6 flex justify-between items-center">
              <h3 className="font-bold text-lg">Trazabilidad del Ticket #{modalTicket.id}</h3>
              <button onClick={() => setModalTicket(null)} className="text-slate-400 hover:text-white text-xl">×</button>
            </div>
            <div className="p-6 space-y-4 text-sm overflow-y-auto">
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

              {modalTicket.resolution_note && (
                <div>
                  <strong className="block text-xs text-emerald-600 uppercase mb-1">Nota de Solución / Cierre</strong>
                  <p className="p-3 bg-emerald-50 rounded-lg text-slate-700 border border-emerald-100 whitespace-pre-wrap">{modalTicket.resolution_note}</p>
                </div>
              )}

              {modalTicket.agent_messages?.length > 0 && (
                <div>
                  <strong className="block text-xs text-slate-400 uppercase mb-1">Mensajes Enviados en Atención</strong>
                  <div className="space-y-1.5">
                    {modalTicket.agent_messages.map((m, idx) => (
                      <div key={idx} className="p-2.5 bg-slate-50 rounded-lg border border-slate-100 text-xs">
                        <span className="font-semibold text-slate-700">{m.sender}</span>
                        <span className="text-slate-400 ml-2">({formatearFecha(m.sent_at)})</span>
                        <p className="text-slate-600 mt-1 whitespace-pre-wrap">{m.text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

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
                  <span className="font-bold" style={{ color: brandColor }}>{formatearMinutos(modalTicket.tiempo_solucion_min)}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// --- 3. MÓDULO DE INDICADORES Y REPORTES BI ---
function ReportesManager({ data, brandColor }) {
  const m = data.metricas || {
    total_tickets: 0, activos: 0, solucionados: 0, csat_promedio: 0,
    total_encuestas: 0, distribucion_estrellas: {}, promedio_solucion_min: 0,
    por_categoria: [], por_ubicacion: []
  };

  const maxCat = m.por_categoria?.length > 0 ? Math.max(...m.por_categoria.map(c => c.total)) : 1;

  return (
    <div className="space-y-6">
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

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <div className="flex items-center gap-2 mb-4 border-b border-slate-100 pb-3">
            <BarChart3 style={{ color: brandColor }} size={22} />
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
                  <div className="h-2.5 rounded-full" style={{ width: `${(cat.total / maxCat) * 100}%`, backgroundColor: brandColor }}></div>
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

      <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
        <div className="flex items-center gap-2 mb-4 border-b border-slate-100 pb-3">
          <MapPin style={{ color: brandColor }} size={22} />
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
                    <span className="bg-slate-100 text-slate-800 font-semibold px-2.5 py-1 rounded-md text-xs">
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

// --- 4. MÓDULO GESTOR DE USUARIOS Y ROLES ---
function UsuariosManager({ data, reloadData, brandColor }) {
  const [editingId, setEditingId] = useState(null);
  const [nombre, setNombre] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rol, setRol] = useState('agent');
  const [asignaciones, setAsignaciones] = useState([]);

  const toggleCategoria = (catId) => {
    if (asignaciones.find(a => a.category_id === catId)) {
      setAsignaciones(asignaciones.filter(a => a.category_id !== catId));
    } else {
      setAsignaciones([...asignaciones, { category_id: catId, prioridad: 1, max_tickets: 2 }]);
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
    setRol(agente.role || 'agent');
    setAsignaciones(agente.categories || []);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const cancelarEdicion = () => {
    setEditingId(null);
    setNombre('');
    setEmail('');
    setPassword('');
    setRol('agent');
    setAsignaciones([]);
  };

  const guardarAgente = async () => {
    if (!nombre || !email || (!editingId && !password)) {
      return alert("Completa nombre, correo y contraseña.");
    }
    if (rol === 'agent' && asignaciones.length === 0) {
      return alert("Asigna al menos 1 categoría de soporte para el agente técnico.");
    }
    const payload = { name: nombre, email, password, role: rol, tenant_id: 1, categories: asignaciones };
    const url = editingId ? `${apiUrl}/api/admin/agents/${editingId}` : `${apiUrl}/api/admin/agents`;
    const method = editingId ? 'PUT' : 'POST';

    const res = await fetch(url, {
      method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
    });

    if (res.ok) {
      alert(editingId ? "Usuario actualizado exitosamente" : "Usuario creado exitosamente");
      cancelarEdicion();
      reloadData();
    } else { alert("Error al guardar usuario"); }
  };

  const cambiarEstadoAgente = async (id) => {
    await fetch(`${apiUrl}/api/admin/agents/${id}/toggle`, { method: 'PUT' });
    reloadData();
  };

  const eliminarAgente = async (id) => {
    if(!window.confirm("¿Seguro que deseas eliminar este usuario? Se borrarán sus reglas de asignación.")) return;
    await fetch(`${apiUrl}/api/admin/agents/${id}`, { method: 'DELETE' }); 
    reloadData();
  };

  const getNombreCategoria = (catId) => data.categorias?.find(c => c.id === catId)?.name || 'Categoría';

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 max-w-5xl mx-auto">
      <div className="flex justify-between items-center mb-8 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <UserPlus style={{ color: brandColor }} size={28} />
          <h2 className="text-2xl font-bold text-slate-800">
            {editingId ? `Editando Usuario: ${nombre}` : 'Gestión de Usuarios, Roles y Reglas de Dispatch'}
          </h2>
        </div>
        {editingId && (
          <button onClick={cancelarEdicion} className="text-sm font-medium text-slate-500 hover:text-slate-800 underline">
            Cancelar edición
          </button>
        )}
      </div>

      <div className="flex flex-col md:flex-row gap-8 mb-12">
        <div className="flex-1 space-y-4">
          <h3 className="font-semibold text-slate-700">Datos de Acceso y Rol</h3>
          <input type="text" placeholder="Nombre completo" value={nombre} onChange={e=>setNombre(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 outline-none" />
          <input type="email" placeholder="Correo electrónico" value={email} onChange={e=>setEmail(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 outline-none" />
          <input type="password" placeholder={editingId ? "Nueva contraseña (opcional)" : "Contraseña de acceso"} value={password} onChange={e=>setPassword(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 outline-none" />
          <div>
            <label className="block text-xs font-bold text-slate-500 uppercase mb-1">Rol en la Plataforma</label>
            <select value={rol} onChange={e => setRol(e.target.value)} className="w-full border border-slate-300 rounded-lg p-3 text-sm bg-white outline-none">
              <option value="agent">Agente de Soporte (Solo ve sus tickets)</option>
              <option value="admin">Administrador (Control total y Auditoría)</option>
            </select>
          </div>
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
                    <input type="checkbox" checked={!!asignado} onChange={() => toggleCategoria(cat.id)} className="w-4 h-4" />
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
              );
            })}
          </div>
          <button onClick={guardarAgente} style={{ backgroundColor: brandColor }} className="w-full hover:opacity-95 text-white font-bold py-3 rounded-lg shadow-sm transition-all">
            {editingId ? 'Guardar Cambios del Usuario' : 'Guardar y Habilitar Usuario'}
          </button>
        </div>
      </div>

      <div className="border-t border-slate-100 pt-8">
        <h3 className="text-lg font-bold text-slate-800 mb-4">Usuarios Registrados</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {data.agentes?.map(ag => (
            <div key={ag.id} className={`p-4 border rounded-xl transition-all ${ag.is_active !== false ? 'bg-slate-50 border-slate-200' : 'bg-slate-100 border-slate-200 opacity-60'}`}>
              <div className="flex justify-between items-start mb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-700">{ag.name}</span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${ag.role === 'admin' ? 'bg-purple-100 text-purple-700' : 'bg-blue-100 text-blue-700'}`}>
                      {ag.role === 'admin' ? 'Admin' : 'Agente'}
                    </span>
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
                    {getNombreCategoria(c.category_id)} <strong style={{ color: brandColor }}>N{c.prioridad}</strong>
                  </span>
                )) : (
                  <span className="text-xs text-slate-400 italic">Sin categorías de Dispatch</span>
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
        </div>
      </div>
    </div>
  );
}

// --- 5. GESTOR DE CATEGORÍAS Y PERSONALIZACIÓN INSTITUCIONAL ---
function ConfiguracionManager({ data, reloadData, brandColor }) {
  const [nuevaCat, setNuevaCat] = useState('');
  const [nombreColegio, setNombreColegio] = useState(data.tenant?.name || 'Liceo de Colombia');
  const [colorCorporativo, setColorCorporativo] = useState(data.tenant?.primary_color || '#f97316');

  useEffect(() => {
    if (data.tenant?.name) setNombreColegio(data.tenant.name);
    if (data.tenant?.primary_color) setColorCorporativo(data.tenant.primary_color);
  }, [data.tenant?.name, data.tenant?.primary_color]);

  const coloresPreset = [
    { nombre: 'Naranja Zyncro', hex: '#f97316' },
    { nombre: 'Azul Institucional', hex: '#2563eb' },
    { nombre: 'Verde Esmeralda', hex: '#059669' },
    { nombre: 'Índigo Real', hex: '#4f46e5' },
    { nombre: 'Rojo Carmesí', hex: '#dc2626' },
    { nombre: 'Morado Corporativo', hex: '#7c3aed' }
  ];

  const crearCategoria = async () => {
    if(!nuevaCat) return;
    await fetch(`${apiUrl}/api/admin/categories`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ name: nuevaCat, tenant_id: 1 }) });
    setNuevaCat(''); reloadData();
  };

  const eliminarCategoria = async (id) => {
    if(!window.confirm("¿Seguro que deseas eliminar esta categoría?")) return;
    const res = await fetch(`${apiUrl}/api/admin/categories/${id}`, { method: 'DELETE' });
    if (!res.ok) alert("No se puede eliminar una categoría con tickets o agentes asignados.");
    reloadData();
  };

  const guardarMarca = async () => {
    const res = await fetch(`${apiUrl}/api/admin/branding`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: nombreColegio, primary_color: colorCorporativo })
    });
    if (res.ok) {
      reloadData();
      alert("Identidad visual actualizada en tiempo real.");
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
      {/* Tarjeta 1: Categorías de Soporte */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
        <div className="flex items-center gap-3 mb-6 border-b border-slate-100 pb-4">
          <Settings style={{ color: brandColor }} size={26} />
          <div>
            <h2 className="text-xl font-bold text-slate-800">Categorías del Bot y Soporte</h2>
            <p className="text-xs text-slate-500">Se actualizan automáticamente en el menú de WhatsApp.</p>
          </div>
        </div>
        <div className="flex gap-3 mb-6">
          <input type="text" value={nuevaCat} onChange={e => setNuevaCat(e.target.value)} placeholder="Ej: Redes y Firewall" className="flex-1 border border-slate-300 rounded-lg p-3 text-sm outline-none" />
          <button onClick={crearCategoria} style={{ backgroundColor: brandColor }} className="text-white font-semibold px-5 py-3 rounded-lg text-sm">Agregar</button>
        </div>
        <div className="space-y-2.5">
          {data.categorias?.map(cat => (
            <div key={cat.id} className="flex justify-between items-center p-3.5 bg-slate-50 border border-slate-200 rounded-xl">
              <span className="font-semibold text-sm text-slate-700">{cat.name}</span>
              <button onClick={() => eliminarCategoria(cat.id)} className="text-red-400 hover:text-red-600 p-1.5"><Trash2 size={18} /></button>
            </div>
          ))}
        </div>
      </div>

      {/* Tarjeta 2: Personalización de Colores por Institución */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 h-fit">
        <div className="flex items-center gap-3 mb-6 border-b border-slate-100 pb-4">
          <Palette style={{ color: brandColor }} size={26} />
          <div>
            <h2 className="text-xl font-bold text-slate-800">Personalización Institucional</h2>
            <p className="text-xs text-slate-500">Adapta el nombre y color de marca de la institución en tiempo real.</p>
          </div>
        </div>

        <div className="space-y-5">
          <div>
            <label className="block text-xs font-bold text-slate-600 uppercase mb-1.5">Nombre de la Institución / Empresa</label>
            <input
              type="text"
              value={nombreColegio}
              onChange={e => setNombreColegio(e.target.value)}
              className="w-full border border-slate-300 rounded-lg p-3 text-sm outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-600 uppercase mb-2">Paleta Corporativa Rápida</label>
            <div className="grid grid-cols-3 gap-2.5">
              {coloresPreset.map(c => (
                <button
                  key={c.hex}
                  type="button"
                  onClick={() => setColorCorporativo(c.hex)}
                  className={`flex items-center gap-2 p-2.5 rounded-xl border text-xs font-semibold transition-all ${colorCorporativo === c.hex ? 'border-slate-900 bg-slate-50 shadow-sm' : 'border-slate-200 hover:bg-slate-50'}`}
                >
                  <span className="w-4 h-4 rounded-full shrink-0" style={{ backgroundColor: c.hex }}></span>
                  <span className="truncate">{c.nombre}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between bg-slate-50 p-4 rounded-xl border border-slate-200">
            <div>
              <span className="text-xs font-bold text-slate-700 block">Selector de Color Personalizado</span>
              <span className="text-xs text-slate-500">Código hexadecimal activo: {colorCorporativo}</span>
            </div>
            <input
              type="color"
              value={colorCorporativo}
              onChange={e => setColorCorporativo(e.target.value)}
              className="w-12 h-10 rounded cursor-pointer border-0 bg-transparent"
            />
          </div>

          <button
            onClick={guardarMarca}
            style={{ backgroundColor: colorCorporativo }}
            className="w-full text-white font-bold py-3.5 rounded-xl shadow-sm hover:opacity-95 transition-all text-sm"
          >
            Aplicar Identidad Visual en Tiempo Real
          </button>
        </div>
      </div>
    </div>
  );
}

// --- 6. LAYOUT, CONTROL DE SESIÓN Y RUTAS POR ROL (SPA) ---
function AppLayout() {
  const location = useLocation();
  const [data, setData] = useState({ tenant: {}, tickets: [], historial: [], metricas: {}, categorias: [], agentes: [] });
  const [currentUser, setCurrentUser] = useState(() => {
    const saved = localStorage.getItem('zyncro_user');
    return saved ? JSON.parse(saved) : null;
  });

  const cargarDatos = () => {
    fetch(`${apiUrl}/api/admin/dashboard`).then(res => res.json()).then(json => setData(json)).catch(e => console.log(e));
  };

  useEffect(() => {
    cargarDatos();
    const id = setInterval(cargarDatos, 3000);
    return () => clearInterval(id);
  }, []);

  const handleLogin = (userData) => {
    localStorage.setItem('zyncro_user', JSON.stringify(userData));
    setCurrentUser(userData);
  };

  const handleLogout = () => {
    localStorage.removeItem('zyncro_user');
    setCurrentUser(null);
  };

  const brandColor = data.tenant?.primary_color || '#f97316';
  const tenantName = data.tenant?.name || 'Liceo de Colombia';

  if (!currentUser) {
    return <LoginScreen onLogin={handleLogin} tenant={data.tenant} />;
  }

  const isAdmin = currentUser.role === 'admin';

  const navItems = isAdmin
    ? [
        { path: "/", name: "Monitor de Tickets", icon: <LayoutDashboard size={20} /> },
        { path: "/historial", name: "Historial SLA", icon: <Clock size={20} /> },
        { path: "/reportes", name: "Indicadores BI", icon: <BarChart3 size={20} /> },
        { path: "/agentes", name: "Usuarios y Reglas", icon: <Users size={20} /> },
        { path: "/config", name: "Categorías y Marca", icon: <Settings size={20} /> }
      ]
    : [
        { path: "/", name: "Mis Tickets Activos", icon: <LayoutDashboard size={20} /> },
        { path: "/historial", name: "Mi Historial SLA", icon: <Clock size={20} /> }
      ];

  return (
    <div className="flex h-screen bg-slate-50 font-sans">
      <aside className="w-64 bg-slate-900 text-white flex flex-col shadow-xl z-10">
        <div className="p-7 pb-6 border-b border-slate-800 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center text-xl shadow-md" style={{ backgroundColor: brandColor }}>
            🦊
          </div>
          <div className="overflow-hidden">
            <h1 className="text-2xl font-bold tracking-tight leading-none">Zyncro</h1>
            <p className="text-[10px] text-slate-400 uppercase tracking-widest mt-1.5 truncate">{tenantName}</p>
          </div>
        </div>

        <nav className="flex-1 px-4 py-6 space-y-2">
          {navItems.map(item => {
            const active = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                style={{ backgroundColor: active ? brandColor : undefined }}
                className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all ${active ? 'text-white font-semibold shadow-sm' : 'text-slate-400 hover:bg-slate-800 hover:text-white'}`}
              >
                {item.icon} {item.name}
              </Link>
            );
          })}
        </nav>

        {/* Tarjeta Inferior de Sesión Activa */}
        <div className="p-4 m-4 bg-slate-800/80 rounded-2xl border border-slate-700/60">
          <div className="flex items-center gap-2.5 mb-3">
            <ShieldCheck size={18} style={{ color: brandColor }} className="shrink-0" />
            <div className="overflow-hidden">
              <p className="text-xs font-bold text-white truncate">{currentUser.name}</p>
              <p className="text-[10px] text-slate-400 uppercase tracking-wider">
                {isAdmin ? 'Rol Administrador' : 'Agente de Soporte'}
              </p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 py-2 bg-slate-900 hover:bg-red-950/60 text-slate-300 hover:text-red-300 rounded-xl text-xs font-semibold transition-colors border border-slate-700"
          >
            <LogOut size={14} /> Cerrar Sesión
          </button>
        </div>
      </aside>

      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard data={data} reloadData={cargarDatos} currentUser={currentUser} brandColor={brandColor} />} />
            <Route path="/historial" element={<HistorialManager data={data} currentUser={currentUser} brandColor={brandColor} />} />
            <Route path="/reportes" element={isAdmin ? <ReportesManager data={data} brandColor={brandColor} /> : <Navigate to="/" />} />
            <Route path="/agentes" element={isAdmin ? <UsuariosManager data={data} reloadData={cargarDatos} brandColor={brandColor} /> : <Navigate to="/" />} />
            <Route path="/config" element={isAdmin ? <ConfiguracionManager data={data} reloadData={cargarDatos} brandColor={brandColor} /> : <Navigate to="/" />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

export default function App() { return <Router><AppLayout /></Router>; }