import { useState } from "react";
import { Link } from "react-router-dom";

import { apiRequest } from "../api.js";

const emptyRoom = { name: "", capacity: "", equipment: "" };

export default function RoomsPage({ token, user, rooms, loading, onChange, feedback }) {
  const [form, setForm] = useState(emptyRoom);
  const isAdmin = user.role === "admin";

  async function addRoom(event) {
    event.preventDefault();
    feedback.clear();
    try {
      await apiRequest("rooms", "rooms/", {
        token,
        method: "POST",
        body: JSON.stringify({ ...form, capacity: Number(form.capacity) }),
      });
      setForm(emptyRoom);
      await onChange();
      feedback.showNotice("Salle ajoutée.");
    } catch (cause) {
      feedback.showError(cause.message);
    }
  }

  async function removeRoom(room) {
    feedback.clear();
    try {
      await apiRequest("rooms", `rooms/${room.id}/`, { token, method: "DELETE" });
      await onChange();
      feedback.showNotice(`Salle « ${room.name} » supprimée.`);
    } catch (cause) {
      feedback.showError(cause.message);
    }
  }

  return (
    <div className="page-stack">
      <section className="card page-card rooms-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">NOS ESPACES</p>
            <h2>Salles de {user.organization.name}</h2>
          </div>
          <span className="count-badge">{rooms.length}</span>
        </div>
        {loading ? (
          <p className="muted">Chargement des salles…</p>
        ) : rooms.length === 0 ? (
          <div className="empty-state compact-empty">
            <p>Aucune salle pour le moment.</p>
            {isAdmin && <small>Ajoutez votre première salle ci-dessous.</small>}
          </div>
        ) : (
          <ul className="room-catalog">
            {rooms.map((room) => (
              <li key={room.id}>
                <span className="room-icon" aria-hidden="true">⌂</span>
                <strong>
                  {room.name}
                  {room.equipment && <small className="equipment">{room.equipment}</small>}
                </strong>
                <span className="capacity">{room.capacity} places</span>
                <Link className="button button-quiet" to={`/reserve?room=${room.id}`}>Réserver</Link>
                {isAdmin && (
                  <button
                    className="cancel-button"
                    onClick={() => removeRoom(room)}
                    aria-label={`Supprimer la salle ${room.name}`}
                  >
                    Supprimer
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {isAdmin && (
        <section className="card page-card booking-card">
          <div className="section-heading">
            <div>
              <p className="eyebrow">ADMINISTRATION · PLAN {user.organization.plan.toUpperCase()}</p>
              <h2>Ajouter une salle</h2>
            </div>
          </div>
          <form className="form-grid" onSubmit={addRoom}>
            <label>
              Nom
              <input
                required
                maxLength={120}
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </label>
            <div className="time-fields">
              <label>
                Capacité
                <input
                  type="number"
                  min={1}
                  required
                  value={form.capacity}
                  onChange={(event) => setForm({ ...form, capacity: event.target.value })}
                />
              </label>
              <label>
                Équipements
                <input
                  placeholder="Écran, visio…"
                  maxLength={255}
                  value={form.equipment}
                  onChange={(event) => setForm({ ...form, equipment: event.target.value })}
                />
              </label>
            </div>
            <button className="button button-primary" type="submit">
              Ajouter la salle <span aria-hidden="true">→</span>
            </button>
          </form>
        </section>
      )}
    </div>
  );
}
