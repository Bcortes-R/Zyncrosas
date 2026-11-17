import { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Users, Settings, Info, Save, CheckCircle2, Trash2, UserPlus } from 'lucide-react';

const apiUrl = window.location.origin.includes('localhost') ? 'http://127.0.0.1:8000' : '';

// --- 1. DASHBOARD PRINCIPAL ---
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
            {data.tickets.map(ticket => {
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

// --- 2. MODULO GESTOR DE USUARIOS (CON EDICIÓN, ESPECIALIDADES Y SUSPENSIÓN) ---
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

// --- 3. GESTOR DE CATEGORÍAS ---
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

// --- 4. LAYOUT Y RUTAS (SPA) ---
function AppLayout() {
  const location = useLocation();
  const [data, setData] = useState({ tickets: [], categorias: [], agentes: [] });

  const cargarDatos = () => {
    fetch(`${apiUrl}/api/admin/dashboard`).then(res => res.json()).then(json => setData(json)).catch(e => console.log(e));
  };

  useEffect(() => { cargarDatos(); const id = setInterval(cargarDatos, 3000); return () => clearInterval(id); }, []);

  const navItems = [
    { path: "/", name: "Monitor de Tickets", icon: <LayoutDashboard size={20} /> },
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
            <Route path="/agentes" element={<UsuariosManager data={data} reloadData={cargarDatos} />} />
            <Route path="/config" element={<ConfiguracionManager data={data} reloadData={cargarDatos} />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

export default function App() { return <Router><AppLayout /></Router>; }