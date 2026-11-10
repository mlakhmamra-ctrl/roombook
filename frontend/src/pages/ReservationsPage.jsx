import { useCallback, useEffect, useState } from "react";

import { apiRequest } from "../api.js";

function formatDate(value) {
  return new Intl.DateTimeFormat("fr-FR", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function ReservationsPage({ token, isAdmin, feedback }) {
  const [reservations, setReservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [wholeOrganization, setWholeOrganization] = useState(false);
  const { showError, showNotice, clear } = feedback;

  const load = useCallback(async () => {
    const path = wholeOrganization ? "reservations/?scope=organization" : "reservations/";
    setReservations(await apiRequest("reservations", path, { token }));
  }, [token, wholeOrganization]);

  useEffect(() => {
    setLoading(true);
    load()
      .catch((cause) => showError(cause.message))
      .finally(() => setLoading(false));
    // showError is recreated each render; only reload when the query changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load]);

  async function cancel(id) {
    clear();
    try {
      await apiRequest("reservations", `reservations/${id}/`, { token, method: "DELETE" });
      await load();
      showNotice("Réservation annulée.");
    } catch (cause) {
      showError(cause.message);
    }
  }

  return (
    <section className="card page-card reservations-card">
      <div className="section-heading">
        <div>
          <p className="eyebrow">{wholeOrganization ? "TOUTE L’ORGANISATION" : "VOTRE AGENDA"}</p>
          <h2>{wholeOrganization ? "Toutes les réservations" : "Mes réservations"}</h2>
        </div>
        <span className="count-badge">{reservations.length}</span>
      </div>
      {isAdmin && (
        <div className="mode-switch scope-switch" aria-label="Réservations affichées">
          <button className={wholeOrganization ? "" : "selected"} onClick={() => setWholeOrganization(false)}>
            Les miennes
          </button>
          <button className={wholeOrganization ? "selected" : ""} onClick={() => setWholeOrganization(true)}>
            Toute l’organisation
          </button>
        </div>
      )}
      {loading ? (
        <p className="muted">Chargement des réservations…</p>
      ) : reservations.length === 0 ? (
        <div className="empty-state">
          <span aria-hidden="true">◷</span>
          <p>Aucune réservation pour l’instant.</p>
          <small>Vos prochains créneaux apparaîtront ici.</small>
        </div>
      ) : (
        <ul className="reservation-list">
          {reservations.map((reservation) => (
            <li className="reservation-item" key={reservation.id}>
              <div className="reservation-icon" aria-hidden="true">⌂</div>
              <div className="reservation-info">
                <strong>{reservation.room_name}</strong>
                <span>
                  {formatDate(reservation.start)} — {formatDate(reservation.end)}
                  {wholeOrganization && ` · ${reservation.username}`}
                </span>
              </div>
              <button
                className="cancel-button"
                onClick={() => cancel(reservation.id)}
                aria-label={`Annuler la réservation de ${reservation.room_name}`}
              >
                Annuler
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
