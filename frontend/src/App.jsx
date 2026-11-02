import { useCallback, useEffect, useState } from "react";

import { apiRequest } from "./api.js";

const emptyAuthForm = { username: "", password: "" };

function formatDate(value) {
  return new Intl.DateTimeFormat("fr-FR", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("roombook-token"));
  const [username, setUsername] = useState(() => localStorage.getItem("roombook-user") || "");
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState(emptyAuthForm);
  const [rooms, setRooms] = useState([]);
  const [reservations, setReservations] = useState([]);
  const [reservationForm, setReservationForm] = useState({ room: "", start: "", end: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loadingRooms, setLoadingRooms] = useState(true);

  const loadReservations = useCallback(async () => {
    if (!token) {
      setReservations([]);
      return;
    }
    const data = await apiRequest("reservations/", { token });
    setReservations(data);
  }, [token]);

  useEffect(() => {
    apiRequest("rooms/")
      .then(setRooms)
      .catch((cause) => setError(cause.message))
      .finally(() => setLoadingRooms(false));
  }, []);

  useEffect(() => {
    if (token) {
      loadReservations().catch((cause) => setError(cause.message));
    }
  }, [loadReservations, token]);

  function signOut() {
    localStorage.removeItem("roombook-token");
    localStorage.removeItem("roombook-user");
    setToken(null);
    setUsername("");
    setReservations([]);
    setNotice("");
    setError("");
  }

  async function submitAuth(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      const path = authMode === "register" ? "auth/register/" : "auth/login/";
      const data = await apiRequest(path, {
        method: "POST",
        body: JSON.stringify(authForm),
      });
      localStorage.setItem("roombook-token", data.token);
      localStorage.setItem("roombook-user", data.username || authForm.username);
      setToken(data.token);
      setUsername(data.username || authForm.username);
      setAuthForm(emptyAuthForm);
      setNotice("Connexion réussie.");
    } catch (cause) {
      setError(cause.message);
    }
  }

  async function submitReservation(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      await apiRequest("reservations/", {
        token,
        method: "POST",
        body: JSON.stringify({
          room: Number(reservationForm.room),
          start: new Date(reservationForm.start).toISOString(),
          end: new Date(reservationForm.end).toISOString(),
        }),
      });
      await loadReservations();
      setReservationForm({ room: "", start: "", end: "" });
      setNotice("Réservation créée.");
    } catch (cause) {
      setError(cause.message);
    }
  }

  async function cancelReservation(id) {
    setError("");
    setNotice("");
    try {
      await apiRequest(`reservations/${id}/`, { token, method: "DELETE" });
      await loadReservations();
      setNotice("Réservation annulée.");
    } catch (cause) {
      setError(cause.message);
    }
  }

  return (
    <main className="page-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="RoomBook, accueil">
          <span className="brand-mark" aria-hidden="true">R</span>
          <span>RoomBook</span>
        </a>
        {token && (
          <div className="account">
            <span>Connecté·e : <strong>{username}</strong></span>
            <button className="button button-quiet" onClick={signOut}>Déconnexion</button>
          </div>
        )}
      </header>

      <section className="hero">
        <p className="eyebrow">ESPACES DE TRAVAIL, SIMPLEMENT</p>
        <h1>Une salle pour<br /><span>vos idées.</span></h1>
        <p className="hero-copy">
          Choisissez un espace, réservez votre créneau, et concentrez-vous sur l’essentiel.
        </p>
      </section>

      {(error || notice) && (
        <div className={`feedback ${error ? "feedback-error" : "feedback-success"}`} role="status">
          <span>{error || notice}</span>
          <button onClick={() => { setError(""); setNotice(""); }} aria-label="Fermer">×</button>
        </div>
      )}

      {!token ? (
        <section className="auth-card card">
          <div className="section-heading">
            <div>
              <p className="eyebrow">VOTRE ESPACE</p>
              <h2>{authMode === "login" ? "Bon retour." : "Créer un compte."}</h2>
            </div>
            <div className="mode-switch" aria-label="Mode d’authentification">
              <button
                className={authMode === "login" ? "selected" : ""}
                onClick={() => { setAuthMode("login"); setError(""); }}
              >
                Connexion
              </button>
              <button
                className={authMode === "register" ? "selected" : ""}
                onClick={() => { setAuthMode("register"); setError(""); }}
              >
                Inscription
              </button>
            </div>
          </div>
          <form className="form-grid" onSubmit={submitAuth}>
            <label>
              Nom d’utilisateur
              <input
                autoComplete="username"
                required
                value={authForm.username}
                onChange={(event) => setAuthForm({ ...authForm, username: event.target.value })}
              />
            </label>
            <label>
              Mot de passe
              <input
                type="password"
                autoComplete={authMode === "login" ? "current-password" : "new-password"}
                minLength={8}
                required
                value={authForm.password}
                onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })}
              />
              {authMode === "register" && <small>8 caractères minimum.</small>}
            </label>
            <button className="button button-primary" type="submit">
              {authMode === "login" ? "Se connecter" : "Créer mon compte"} <span aria-hidden="true">→</span>
            </button>
          </form>
        </section>
      ) : (
        <div className="dashboard">
          <section className="card rooms-card">
            <div className="section-heading">
              <div>
                <p className="eyebrow">NOS ESPACES</p>
                <h2>Salles disponibles</h2>
              </div>
              <span className="count-badge">{rooms.length}</span>
            </div>
            {loadingRooms ? (
              <p className="muted">Chargement des salles…</p>
            ) : rooms.length === 0 ? (
              <div className="empty-state compact-empty">
                <p>Aucune salle disponible pour le moment.</p>
              </div>
            ) : (
              <ul className="room-catalog">
                {rooms.map((room) => (
                  <li key={room.id}>
                    <span className="room-icon" aria-hidden="true">⌂</span>
                    <strong>{room.name}</strong>
                    <span className="capacity">{room.capacity} places</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card booking-card">
            <div className="section-heading">
              <div>
                <p className="eyebrow">NOUVEAU CRÉNEAU</p>
                <h2>Réserver une salle</h2>
              </div>
              <span className="step-badge">01</span>
            </div>
            {loadingRooms ? (
              <p className="muted">Chargement des salles…</p>
            ) : rooms.length === 0 ? (
              <p className="muted">Aucune salle disponible pour le moment.</p>
            ) : (
              <form className="form-grid" onSubmit={submitReservation}>
                <label>
                  Salle
                  <select
                    required
                    value={reservationForm.room}
                    onChange={(event) => setReservationForm({ ...reservationForm, room: event.target.value })}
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
                      value={reservationForm.start}
                      onChange={(event) => setReservationForm({ ...reservationForm, start: event.target.value })}
                    />
                  </label>
                  <label>
                    Fin
                    <input
                      type="datetime-local"
                      required
                      value={reservationForm.end}
                      onChange={(event) => setReservationForm({ ...reservationForm, end: event.target.value })}
                    />
                  </label>
                </div>
                <button className="button button-primary" type="submit">
                  Confirmer la réservation <span aria-hidden="true">→</span>
                </button>
              </form>
            )}
          </section>

          <section className="card reservations-card">
            <div className="section-heading">
              <div>
                <p className="eyebrow">VOTRE AGENDA</p>
                <h2>Mes réservations</h2>
              </div>
              <span className="count-badge">{reservations.length}</span>
            </div>
            {reservations.length === 0 ? (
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
                      <span>{formatDate(reservation.start)} — {formatDate(reservation.end)}</span>
                    </div>
                    <button
                      className="cancel-button"
                      onClick={() => cancelReservation(reservation.id)}
                      aria-label={`Annuler la réservation de ${reservation.room_name}`}
                    >
                      Annuler
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}

      <footer className="footer">
        <span>RoomBook</span>
        <span>Le bon espace, au bon moment.</span>
      </footer>
    </main>
  );
}
