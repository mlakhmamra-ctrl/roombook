import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useNavigate } from "react-router-dom";

import { apiRequest } from "./api.js";
import AuthPage from "./pages/AuthPage.jsx";
import ReservationsPage from "./pages/ReservationsPage.jsx";
import ReservePage from "./pages/ReservePage.jsx";
import RoomsPage from "./pages/RoomsPage.jsx";

function RequireAuth({ token, children }) {
  return token ? children : <Navigate to="/login" replace />;
}

function GuestOnly({ token, children }) {
  return token ? <Navigate to="/rooms" replace /> : children;
}

export default function App() {
  const navigate = useNavigate();
  const [token, setToken] = useState(() => localStorage.getItem("roombook-token"));
  const [username, setUsername] = useState(() => localStorage.getItem("roombook-user") || "");
  const [rooms, setRooms] = useState([]);
  const [loadingRooms, setLoadingRooms] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const feedback = {
    showError: (message) => { setNotice(""); setError(message); },
    showNotice: (message) => { setError(""); setNotice(message); },
    clear: () => { setError(""); setNotice(""); },
  };

  useEffect(() => {
    apiRequest("rooms/")
      .then(setRooms)
      .catch((cause) => setError(cause.message))
      .finally(() => setLoadingRooms(false));
  }, []);

  function signIn(data) {
    localStorage.setItem("roombook-token", data.token);
    localStorage.setItem("roombook-user", data.username);
    setToken(data.token);
    setUsername(data.username);
    feedback.showNotice("Connexion réussie.");
    navigate("/rooms", { replace: true });
  }

  function signOut() {
    localStorage.removeItem("roombook-token");
    localStorage.removeItem("roombook-user");
    setToken(null);
    setUsername("");
    feedback.clear();
    navigate("/login", { replace: true });
  }

  return (
    <main className="page-shell">
      <header className="topbar">
        <Link className="brand" to="/" aria-label="RoomBook, accueil">
          <span className="brand-mark" aria-hidden="true">R</span>
          <span>RoomBook</span>
        </Link>
        {token && (
          <div className="account">
            <span>Connecté·e : <strong>{username}</strong></span>
            <button className="button button-quiet" onClick={signOut}>Déconnexion</button>
          </div>
        )}
      </header>

      {token && (
        <nav className="main-nav" aria-label="Navigation principale">
          <NavLink to="/rooms" onClick={feedback.clear}>Salles</NavLink>
          <NavLink to="/reserve" onClick={feedback.clear}>Réserver</NavLink>
          <NavLink to="/reservations" onClick={feedback.clear}>Mes réservations</NavLink>
        </nav>
      )}

      <section className="hero">
        <p className="eyebrow">ESPACES DE TRAVAIL, SIMPLEMENT</p>
        <h1>Réservez votre salle<br /><span>en un clic.</span></h1>
        <p className="hero-copy">
          Choisissez un espace, réservez votre créneau, et concentrez-vous sur l’essentiel.
        </p>
      </section>

      {(error || notice) && (
        <div className={`feedback ${error ? "feedback-error" : "feedback-success"}`} role="status">
          <span>{error || notice}</span>
          <button onClick={feedback.clear} aria-label="Fermer">×</button>
        </div>
      )}

      <Routes>
        <Route path="/" element={<Navigate to={token ? "/rooms" : "/login"} replace />} />
        <Route
          path="/login"
          element={<GuestOnly token={token}><AuthPage mode="login" onSignIn={signIn} feedback={feedback} /></GuestOnly>}
        />
        <Route
          path="/register"
          element={<GuestOnly token={token}><AuthPage mode="register" onSignIn={signIn} feedback={feedback} /></GuestOnly>}
        />
        <Route
          path="/rooms"
          element={<RequireAuth token={token}><RoomsPage rooms={rooms} loading={loadingRooms} /></RequireAuth>}
        />
        <Route
          path="/reserve"
          element={
            <RequireAuth token={token}>
              <ReservePage token={token} rooms={rooms} loading={loadingRooms} feedback={feedback} />
            </RequireAuth>
          }
        />
        <Route
          path="/reservations"
          element={<RequireAuth token={token}><ReservationsPage token={token} feedback={feedback} /></RequireAuth>}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      <footer className="footer">
        <span>RoomBook</span>
        <span>Le bon espace, au bon moment.</span>
      </footer>
    </main>
  );
}
