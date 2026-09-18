import { useState, useEffect } from 'react';

function App() {
  const [data, setData] = useState({ tickets: [], categorias: [], agentes: [] });

  // En producción, consulta a la misma URL. En desarrollo, a tu localhost.
  const apiUrl = window.location.origin.includes('localhost') ? 'http://127.0.0.1:8000' : '';

  useEffect(() => {
    fetch(`${apiUrl}/api/admin/dashboard`)
      .then(res => res.json())
      .then(json => setData(json))
      .catch(err => console.error(err));
  }, []);

  return (
    <div className="flex h-screen bg-gray-50 font-sans">
      {/* Sidebar Elegante */}
      <aside className="w-64 bg-slate-900 text-white flex flex-col shadow-xl">
        <div className="p-6 border-b border-slate-800">
          <h1 className="text-2xl font-bold text-orange-500">🦊 Zyncro</h1>
          <p className="text-xs text-slate-400 mt-1">Liceo de Colombia Bilingüe</p>
        </div>
        <nav className="flex-1 p-4">
          <a href="#" className="block px-4 py-3 bg-slate-800 rounded-lg border-l-4 border-orange-500 font-medium shadow">
            Panel de Control
          </a>
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-10 overflow-y-auto">
        <header className="mb-8">
          <h2 className="text-3xl font-bold text-slate-800">Command Center</h2>
          <p className="text-slate-500">Gestión de tickets e infraestructura en tiempo real</p>
        </header>

        {/* Tickets Activos */}
        <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 mb-8">
          <h3 className="text-xl font-semibold text-slate-800 mb-4 border-b pb-2">🎫 Casos Activos</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="bg-slate-50 text-slate-600 text-sm">
                  <th className="p-4 font-semibold rounded-tl-lg">ID</th>
                  <th className="p-4 font-semibold">Falla Reportada</th>
                  <th className="p-4 font-semibold">Detalle del Usuario</th>
                  <th className="p-4 font-semibold">Estado</th>
                  <th className="p-4 font-semibold rounded-tr-lg">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.tickets.map(ticket => (
                  <tr key={ticket.id} className="hover:bg-gray-50 transition-colors">
                    <td className="p-4 text-sm text-gray-500">#{ticket.id}</td>
                    <td className="p-4 text-sm font-medium text-slate-900">{ticket.title}</td>
                    <td className="p-4 text-sm text-slate-600">{ticket.description}</td>
                    <td className="p-4">
                      <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
                        ticket.status === 'open' ? 'bg-green-100 text-green-700' :
                        ticket.status === 'En espera' ? 'bg-yellow-100 text-yellow-700' : 'bg-blue-100 text-blue-700'
                      }`}>
                        {ticket.status}
                      </span>
                    </td>
                    <td className="p-4">
                      <button className="text-xs bg-orange-500 hover:bg-orange-600 text-white px-3 py-1.5 rounded shadow transition-colors">
                        Gestionar
                      </button>
                    </td>
                  </tr>
                ))}
                {data.tickets.length === 0 && (
                  <tr><td colSpan="5" className="p-4 text-center text-slate-400">No hay tickets activos</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;