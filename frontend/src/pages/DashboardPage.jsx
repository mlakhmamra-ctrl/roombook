import { useEffect, useState } from "react";

import { apiRequest } from "../api.js";

export default function DashboardPage({ token, feedback }) {
  const [stats, setStats] = useState(null);

  useEffect(() => {
    apiRequest("reservations", "dashboard/", { token })
      .then(setStats)
      .catch((cause) => feedback.showError(cause.message));
    // feedback is recreated each render; only reload when the token changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  if (!stats) {
    return (
      <section className="card page-card rooms-card">
        <p className="muted">Chargement du tableau de bord…</p>
      </section>
    );
  }

  const tiles = [
    { label: "Mes réservations à venir", value: stats.my_upcoming },
    { label: "Réservations aujourd’hui", value: stats.today },
    { label: "Sur les 7 prochains jours", value: stats.next_7_days },
  ];

  return (
    <div className="page-stack">
      <section className="stat-row" aria-label="Indicateurs">
        {tiles.map((tile) => (
          <div className="card stat-tile" key={tile.label}>
            <span className="stat-value">{tile.value}</span>
            <span className="stat-label">{tile.label}</span>
          </div>
        ))}
      </section>

      <section className="card page-card rooms-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">7 PROCHAINS JOURS</p>
            <h2>Occupation par salle</h2>
          </div>
        </div>
        {stats.by_room.length === 0 ? (
          <div className="empty-state compact-empty">
            <p>Aucune réservation prévue cette semaine.</p>
          </div>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr><th>Salle</th><th>Réservations</th><th>Heures réservées</th></tr>
              </thead>
              <tbody>
                {stats.by_room.map((room) => (
                  <tr key={room.room_id}>
                    <td>{room.room_name}</td>
                    <td>{room.reservations}</td>
                    <td>{room.hours.toLocaleString("fr-FR")} h</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
