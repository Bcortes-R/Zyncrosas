import { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Users, BarChart3, Info, Save, CheckCircle2 } from 'lucide-react';

const apiUrl = window.location.origin.includes('localhost') ? 'http://127.0.0.1:8000' : '';

// --- 1. COMPONENTE: DASHBOARD PRINCIPAL (TICKETS EN TIEMPO REAL) ---
function Dashboard() {
  const [tickets, setTickets] = useState([]);
  const [localStatuses, setLocalStatuses] = useState({});
  const [modalData, setModalData] = useState(null);

  // Polling: Consulta la BD cada 3 segundos sin recargar la página
  useEffect(() => {
    const fetchTickets = () => {
      fetch(`${apiUrl}/api/admin/dashboard`)
        .then(res => res.json())
        .then(json => setTickets(json.tickets || []))
        .catch(err => console.error("Error de conexión silencioso"));
    };
    fetchTickets(); // Carga inicial
    const interval = setInterval(fetchTickets, 3000);
    return () => clearInterval(interval);
  }, []);

  const handleStatusSelect = (ticketId, newStatus) => {
    setLocalStatuses(prev => ({ ...prev, [ticketId]: newStatus }));
  };

  const guardarCambio = async (ticket) => {
    const nuevoEstado = localStatuses[ticket.id];
    if (!nuevoEstado || nuevoEstado === ticket.status) return alert("No hay cambios para guardar");

    let payload = { status: nuevoEstado };
    if (nuevoEstado === 'En espera') {
      const motivo = prompt("Ingrese el motivo de la pausa para notificar al usuario:");
      if (!motivo) return;
      payload.motivo_espera = motivo;
    }

    try {
      const res = await fetch(`${apiUrl}/api/tickets/${ticket.id}/status`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        setLocalStatuses(prev => {
            const next = {...prev};
            delete next[ticket.id];
            return next;
        });
      }
    } catch (e) { alert("Error de red al guardar"); }
  };

  // Lógica de dinamismo de estados según la regla de negocio
  const getOpcionesEstado = (estadoActualBD) => {
    if (estadoActualBD === 'open') return ['open', 'En proceso'];
    if (estadoActualBD === 'En proceso') return ['En proceso', 'En espera', 'Solucionado'];
    if (estadoActualBD === 'En espera') return ['En espera', 'En proceso'];
    return [estadoActualBD]; // Si es Solucionado u otro, se bloquea
  };

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold text-slate-800 tracking-tight">Monitor de Operaciones</h2>
        <span className="flex items-center gap-2 text-sm font-medium text-green-600 bg-green-50 px-3 py-1 rounded-full">
          <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse"></span> Sistema en línea
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider">
              <th className="p-4 font-semibold rounded-tl-xl w-16">ID</th>
              <th className="p-4 font-semibold w-48">Categoría</th>
              <th className="p-4 font-semibold w-48">Agente Asignado</th>
              <th className="p-4 font-semibold w-48">Control de Estado</th>
              <th className="p-4 font-semibold w-32 text-center">Detalles</th>
              <th className="p-4 font-semibold rounded-tr-xl w-32 text-center">Acción</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tickets.map(ticket => {
              const isSolucionado = ticket.status === 'Solucionado';
              const currentSelectValue = localStatuses[ticket.id] || ticket.status;
              const opcionesHabilitadas = getOpcionesEstado(ticket.status);

              return (
                <tr key={ticket.id} className={`transition-colors ${isSolucionado ? 'bg-slate-50/50 opacity-75' : 'hover:bg-slate-50/50'}`}>
                  <td className="p-4 text-sm font-medium text-slate-900">#{ticket.id}</td>
                  <td className="p-4 text-sm text-slate-600">{ticket.category_id}</td>
                  <td className="p-4 text-sm text-slate-600">{ticket.assigned_agent_id ? `Agente ${ticket.assigned_agent_id}` : 'Pendiente'}</td>
                  
                  <td className="p-4">
                    {isSolucionado ? (
                      <span className="flex items-center gap-1.5 text-sm font-semibold text-emerald-600 bg-emerald-50 border border-emerald-100 px-3 py-1.5 rounded-lg w-fit">
                        <CheckCircle2 size={16} /> Caso Sellado
                      </span>
                    ) : (
                      <select 
                        value={currentSelectValue}
                        onChange={(e) => handleStatusSelect(ticket.id, e.target.value)}
                        className="w-full text-sm border-slate-200 text-slate-700 bg-white rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none p-2 border shadow-sm transition-all"
                      >
                        {opcionesHabilitadas.map(op => (
                          <option key={op} value={op}>
                            {op === 'open' ? '📌 Asignado' : op === 'En proceso' ? '⚙️ En proceso' : op === 'En espera' ? '⏸️ En espera' : '✅ Solucionado'}
                          </option>
                        ))}
                      </select>
                    )}
                  </td>

                  <td className="p-4 text-center">
                    <button onClick={() => setModalData(ticket)} className="inline-flex items-center justify-center p-2 text-slate-400 hover:text-orange-500 hover:bg-orange-50 rounded-lg transition-colors">
                      <Info size={20} />
                    </button>
                  </td>

                  <td className="p-4 text-center">
                    {!isSolucionado && (
                      <button 
                        onClick={() => guardarCambio(ticket)}
                        disabled={!localStatuses[ticket.id] || localStatuses[ticket.id] === ticket.status}
                        className="inline-flex items-center justify-center p-2 text-white bg-slate-900 hover:bg-slate-800 disabled:bg-slate-200 disabled:text-slate-400 rounded-lg shadow-sm transition-all"
                      >
                        <Save size={18} />
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* VENTANA MODAL FLOTANTE (DETALLES DEL TICKET) */}
      {modalData && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-md w-full overflow-hidden animate-in fade-in zoom-in duration-200">
            <div className="bg-slate-50 border-b border-slate-100 p-6 flex justify-between items-center">
              <h3 className="text-lg font-bold text-slate-800">Detalles del Ticket #{modalData.id}</h3>
              <button onClick={() => setModalData(null)} className="text-slate-400 hover:text-slate-600 font-bold text-xl">&times;</button>
            </div>
            <div className="p-6 space-y-4 text-sm text-slate-600">
              <div><strong className="block text-xs uppercase tracking-wider text-slate-400 mb-1">Teléfono / Identificador</strong><span className="text-slate-900 font-medium">{modalData.contact_phone}</span></div>
              <div><strong className="block text-xs uppercase tracking-wider text-slate-400 mb-1">Falla Reportada & Ubicación</strong><span className="text-slate-900 font-medium">{modalData.description}</span></div>
              {modalData.rating && (
                <div className="mt-4 pt-4 border-t border-slate-100">
                  <strong className="block text-xs uppercase tracking-wider text-orange-500 mb-1">Calificación de Satisfacción</strong>
                  <span className="text-2xl font-bold text-orange-500">⭐ {modalData.rating}/5</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// --- 2. COMPONENTES PLACEHOLDER (USUARIOS Y REPORTES) ---
function UsuariosManager() {
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 h-96 flex flex-col items-center justify-center text-slate-400">
      <Users size={48} className="mb-4 opacity-50" />
      <h2 className="text-2xl font-bold text-slate-800 mb-2">Módulo de Usuarios y Agentes</h2>
      <p>Aquí construiremos el CRUD de perfiles y la asignación de categorías/prioridad.</p>
    </div>
  );
}

function ReportesDashboard() {
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 h-96 flex flex-col items-center justify-center text-slate-400">
      <BarChart3 size={48} className="mb-4 opacity-50" />
      <h2 className="text-2xl font-bold text-slate-800 mb-2">Módulo de Reportería Empresarial</h2>
      <p>Aquí integraremos Recharts para los gráficos de productividad y volumen de tickets.</p>
    </div>
  );
}

// --- 3. LAYOUT PRINCIPAL Y ENRUTADOR ---
function AppLayout() {
  const location = useLocation();
  const navItems = [
    { path: "/", name: "Monitor", icon: <LayoutDashboard size={20} /> },
    { path: "/usuarios", name: "Agentes y Permisos", icon: <Users size={20} /> },
    { path: "/reportes", name: "Inteligencia", icon: <BarChart3 size={20} /> }
  ];

  return (
    <div className="flex h-screen bg-slate-50 font-sans">
      <aside className="w-64 bg-slate-900 text-white flex flex-col shadow-xl z-10">
        <div className="p-8 pb-6 border-b border-slate-800 flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-orange-400 to-orange-600 flex items-center justify-center text-xl shadow-lg">🦊</div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Zyncro</h1>
            <p className="text-[10px] text-slate-400 uppercase tracking-widest mt-1">Liceo de Colombia</p>
          </div>
        </div>
        <nav className="flex-1 px-4 py-6 space-y-2">
          {navItems.map(item => {
            const isActive = location.pathname === item.path;
            return (
              <Link key={item.path} to={item.path} className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-200 ${isActive ? 'bg-orange-500 text-white shadow-md shadow-orange-500/20 font-medium' : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'}`}>
                {item.icon} {item.name}
              </Link>
            );
          })}
        </nav>
      </aside>
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/usuarios" element={<UsuariosManager />} />
            <Route path="/reportes" element={<ReportesDashboard />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return <Router><AppLayout /></Router>;
}