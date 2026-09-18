import { useState, useEffect } from 'react';

function App() {
  const [data, setData] = useState({ tickets: [], categorias: [], agentes: [] });
  
  // Estados para los formularios
  const [catName, setCatName] = useState('');
  const [agentForm, setAgentForm] = useState({ name: '', email: '', password: '' });
  const [prioForm, setPrioForm] = useState({ agent_id: '', category_id: '', prioridad: 1, max_tickets: 2 });

  const apiUrl = window.location.origin.includes('localhost') ? 'http://127.0.0.1:8000' : '';

  const cargarDatos = () => {
    fetch(`${apiUrl}/api/admin/dashboard`)
      .then(res => res.json())
      .then(json => setData(json))
      .catch(err => console.error(err));
  };

  useEffect(() => {
    cargarDatos();
  }, []);

  // --- FUNCIONES DE GESTIÓN (FASE B) ---
  const actualizarTicket = async (id, nuevoEstado) => {
    let payload = { status: nuevoEstado };
    
    if (nuevoEstado === 'En espera') {
        const motivo = prompt("Ingrese el motivo de la pausa (El usuario lo recibirá por WhatsApp):");
        if (!motivo) return;
        payload.motivo_espera = motivo;
    }
    
    try {
        const res = await fetch(`${apiUrl}/api/tickets/${id}/status`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const result = await res.json();
        alert(result.mensaje || "Actualizado");
        cargarDatos();
    } catch (e) { alert("Error de conexión"); }
  };

  // --- FUNCIONES DE ADMINISTRACIÓN (FASE C) ---
  const crearCategoria = async () => {
    if(!catName) return alert('Ingrese un nombre');
    const res = await fetch(`${apiUrl}/api/admin/categories`, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ name: catName, tenant_id: 1 })
    });
    alert(await res.json().then(d => d.mensaje || d.detail));
    setCatName('');
    cargarDatos();
  };

  const crearAgente = async () => {
    if(!agentForm.name || !agentForm.email || !agentForm.password) return alert('Complete los datos');
    const res = await fetch(`${apiUrl}/api/admin/agents`, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ ...agentForm, tenant_id: 1 })
    });
    alert(await res.json().then(d => d.mensaje || d.detail));
    setAgentForm({ name: '', email: '', password: '' });
    cargarDatos();
  };

  const asignarPrioridad = async () => {
    if(!prioForm.agent_id || !prioForm.category_id) return alert('Seleccione agente y categoría');
    const res = await fetch(`${apiUrl}/api/admin/priorities`, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            agent_id: parseInt(prioForm.agent_id),
            category_id: parseInt(prioForm.category_id),
            prioridad: parseInt(prioForm.prioridad),
            max_tickets_simultaneos: parseInt(prioForm.max_tickets)
        })
    });
    alert(await res.json().then(d => d.mensaje || d.detail));
  };

  return (
    <div className="flex h-screen bg-gray-50 font-sans">
      <aside className="w-64 bg-slate-900 text-white flex flex-col shadow-xl">
        <div className="p-6 border-b border-slate-800">
          <h1 className="text-2xl font-bold text-orange-500">🦊 Zyncro</h1>
          <p className="text-xs text-slate-400 mt-1">Liceo de Colombia Bilingüe</p>
        </div>
        <nav className="flex-1 p-4">
          <a href="#" className="block px-4 py-3 bg-slate-800 rounded-lg border-l-4 border-orange-500 font-medium shadow">Command Center</a>
        </nav>
      </aside>

      <main className="flex-1 p-10 overflow-y-auto">
        <header className="mb-8">
          <h2 className="text-3xl font-bold text-slate-800">Command Center</h2>
          <p className="text-slate-500">Gestión de tickets y configuración del sistema</p>
        </header>

        {/* MÓDULO DE AGENTES: Tickets Activos */}
        <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 mb-8">
          <h3 className="text-xl font-semibold text-slate-800 mb-4 border-b pb-2">🎫 Casos Activos</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="bg-slate-50 text-slate-600 text-sm">
                  <th className="p-4 font-semibold rounded-tl-lg">ID</th>
                  <th className="p-4 font-semibold">Falla Reportada</th>
                  <th className="p-4 font-semibold">Detalle / Teléfono</th>
                  <th className="p-4 font-semibold">Estado</th>
                  <th className="p-4 font-semibold rounded-tr-lg">Acciones de Gestión</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.tickets.map(ticket => (
                  <tr key={ticket.id} className="hover:bg-gray-50 transition-colors">
                    <td className="p-4 text-sm text-gray-500">#{ticket.id}</td>
                    <td className="p-4 text-sm font-medium text-slate-900">{ticket.title}</td>
                    <td className="p-4 text-sm text-slate-600">{ticket.description} <br/><span className="text-xs text-slate-400">{ticket.contact_phone}</span></td>
                    <td className="p-4">
                      <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
                        ticket.status === 'open' ? 'bg-green-100 text-green-700' :
                        ticket.status === 'En espera' ? 'bg-yellow-100 text-yellow-700' : 'bg-blue-100 text-blue-700'
                      }`}>
                        {ticket.status}
                      </span>
                    </td>
                    <td className="p-4 flex gap-2">
                      <button onClick={() => actualizarTicket(ticket.id, 'En proceso')} className="text-xs bg-blue-500 hover:bg-blue-600 text-white px-2 py-1.5 rounded shadow">En Proceso</button>
                      <button onClick={() => actualizarTicket(ticket.id, 'En espera')} className="text-xs bg-yellow-500 hover:bg-yellow-600 text-white px-2 py-1.5 rounded shadow">Pausar</button>
                      <button onClick={() => actualizarTicket(ticket.id, 'Solucionado')} className="text-xs bg-green-500 hover:bg-green-600 text-white px-2 py-1.5 rounded shadow">Resolver</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* MÓDULO DE ADMINISTRADOR: Configuración */}
        <section className="grid grid-cols-1 md:grid-cols-2 gap-8 mb-8">
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                <h3 className="text-xl font-semibold text-slate-800 mb-4 border-b pb-2">📁 Nueva Categoría</h3>
                <div className="space-y-4">
                    <input type="text" value={catName} onChange={e => setCatName(e.target.value)} className="w-full border border-gray-300 rounded-lg p-2 focus:outline-none focus:border-orange-500" placeholder="Ej: Redes y Firewall" />
                    <button onClick={crearCategoria} className="w-full bg-slate-800 hover:bg-slate-900 text-white font-medium py-2 rounded-lg">Crear Categoría</button>
                </div>
            </div>

            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                <h3 className="text-xl font-semibold text-slate-800 mb-4 border-b pb-2">👨‍💻 Registrar Agente</h3>
                <div className="space-y-4">
                    <input type="text" value={agentForm.name} onChange={e => setAgentForm({...agentForm, name: e.target.value})} className="w-full border border-gray-300 rounded-lg p-2 focus:outline-none focus:border-orange-500" placeholder="Nombre del Técnico" />
                    <div className="grid grid-cols-2 gap-4">
                        <input type="email" value={agentForm.email} onChange={e => setAgentForm({...agentForm, email: e.target.value})} className="w-full border border-gray-300 rounded-lg p-2 focus:outline-none focus:border-orange-500" placeholder="Correo" />
                        <input type="password" value={agentForm.password} onChange={e => setAgentForm({...agentForm, password: e.target.value})} className="w-full border border-gray-300 rounded-lg p-2 focus:outline-none focus:border-orange-500" placeholder="Contraseña" />
                    </div>
                    <button onClick={crearAgente} className="w-full bg-slate-800 hover:bg-slate-900 text-white font-medium py-2 rounded-lg">Dar de alta Agente</button>
                </div>
            </div>
        </section>

        <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 mb-10">
            <h3 className="text-xl font-semibold text-slate-800 mb-4 border-b pb-2">⚖️ Motor de Asignación (Reglas)</h3>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-4">
                <select onChange={e => setPrioForm({...prioForm, agent_id: e.target.value})} className="w-full border border-gray-300 rounded-lg p-2 focus:outline-none focus:border-orange-500">
                    <option value="">Seleccione Agente...</option>
                    {data.agentes.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
                </select>
                <select onChange={e => setPrioForm({...prioForm, category_id: e.target.value})} className="w-full border border-gray-300 rounded-lg p-2 focus:outline-none focus:border-orange-500">
                    <option value="">Seleccione Categoría...</option>
                    {data.categorias.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
                <input type="number" value={prioForm.prioridad} onChange={e => setPrioForm({...prioForm, prioridad: e.target.value})} min="1" max="5" placeholder="Prioridad (1-5)" className="w-full border border-gray-300 rounded-lg p-2" title="Prioridad" />
                <input type="number" value={prioForm.max_tickets} onChange={e => setPrioForm({...prioForm, max_tickets: e.target.value})} min="1" placeholder="Límite Tickets" className="w-full border border-gray-300 rounded-lg p-2" title="Límite Simultáneo" />
            </div>
            <button onClick={asignarPrioridad} className="w-full bg-orange-500 hover:bg-orange-600 text-white font-medium py-2 rounded-lg">Vincular Regla al Algoritmo</button>
        </section>
      </main>
    </div>
  );
}

export default App;