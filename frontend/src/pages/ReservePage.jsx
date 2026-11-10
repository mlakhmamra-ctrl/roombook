import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { apiRequest } from "../api.js";

export default function ReservePage({ token, rooms, loading, feedback }) {
  const [searchParams] = useSearchParams();
  const [form, setForm] = useState({ room: searchParams.get("room") || "", start: "", end: "" });

  async function submit(event) {
    event.preventDefault();
    feedback.clear();
    try {
      await apiRequest("reservations", "reservations/", {
        token,
        method: "POST",
        body: JSON.stringify({
          room: Number(form.room),
          start: new Date(form.start).toISOString(),
          end: new Date(form.end).toISOString(),
        }),
      });
      setForm({ room: "", start: "", end: "" });
      feedback.showNotice("Réservation créée.");
    } catch (cause) {
      feedback.showError(cause.message);
    }
  }

  return (
    <section className="card page-card booking-card">
      <div className="section-heading">
        <div>
          <p className="eyebrow">NOUVEAU CRÉNEAU</p>
          <h2>Réserver une salle</h2>
        </div>
        <span className="step-badge">01</span>
      </div>
      {loading ? (
        <p className="muted">Chargement des salles…</p>
      ) : rooms.length === 0 ? (
        <p className="muted">Aucune salle disponible pour le moment.</p>
      ) : (
        <form className="form-grid" onSubmit={submit}>
          <label>
            Salle
            <select
              required
              value={form.room}
              onChange={(event) => setForm({ ...form, room: event.target.value })}
            >
              <option value="">Choisir une salle</option>
              {rooms.map((room) => (
                <option key={room.id} value={room.id}>
                  {room.name} · {room.capacity} places
                </option>
              ))}
            </select>
          </label>
          <div className="time-fields">
            <label>
              Début
              <input
                type="datetime-local"
                required
                value={form.start}
                onChange={(event) => setForm({ ...form, start: event.target.value })}
              />
            </label>
            <label>
              Fin
              <input
                type="datetime-local"
                required
                value={form.end}
                onChange={(event) => setForm({ ...form, end: event.target.value })}
              />
            </label>
          </div>
          <button className="button button-primary" type="submit">
            Confirmer la réservation <span aria-hidden="true">→</span>
          </button>
        </form>
      )}
    </section>
  );
}
