import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useNavigate } from "react-router-dom";

import { apiRequest, setUnauthorizedHandler } from "./api.js";
import AuthPage from "./pages/AuthPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import MembersPage from "./pages/MembersPage.jsx";
import ReservationsPage from "./pages/ReservationsPage.jsx";
import ReservePage from "./pages/ReservePage.jsx";
import RoomsPage from "./pages/RoomsPage.jsx";

const SESSION_KEY = "roombook-session";

function loadSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY)) || null;
  } catch {
    return null;
  }
}

function RequireAuth({ session, adminOnly = false, children }) {
  if (!session) return <Navigate to="/login" replace />;
  if (adminOnly && session.user.role !== "admin") return <Navigate to="/dashboard" replace />;
  return children;
}

function GuestOnly({ session, children }) {
  return session ? <Navigate to="/dashboard" replace /> : children;
}

export default function App() {
  const navigate = useNavigate();
  const [session, setSession] = useState(loadSession);
  const [rooms, setRooms] = useState([]);
  const [loadingRooms, setLoadingRooms] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const token = session?.token;
  const user = session?.user;
  const isAdmin = user?.role === "admin";

  const feedback = {
    showError: (message) => { setNotice(""); setError(message); },
    showNotice: (message) => { setError(""); setNotice(message); },
    clear: () => { setError(""); setNotice(""); },
  };

  const signOut = useCallback((message = "") => {
    localStorage.removeItem(SESSION_KEY);
    setSession(null);
    setRooms([]);
    setNotice("");
    setError(message);
    navigate("/login", { replace: true });
  }, [navigate]);

  useEffect(() => {
    setUnauthorizedHandler(() => signOut("Session expirée, reconnectez-vous."));
  }, [signOut]);

  const loadRooms = useCallback(async () => {
    if (!token) return;
    setLoadingRooms(true);
    try {
      setRooms(await apiRequest("rooms", "rooms/", { token }));
    } catch (cause) {
      setError(cause.message);
    } finally {
      setLoadingRooms(false);
    }
  }, [token]);

  useEffect(() => {
    loadRooms();
  }, [loadRooms]);

  function signIn(data) {
    localStorage.setItem(SESSION_KEY, JSON.stringify(data));
    setSession(data);
    feedback.showNotice("Connexion réussie.");
    navigate("/dashboard", { replace: true });
  }

  return (
    <main className="page-shell">
      <header className="topbar">
        <Link className="brand" to="/" aria-label="RoomBook, accueil">
          <span className="brand-mark" aria-hidden="true">R</span>
          <span>RoomBook</span>
        </Link>
        {user && (
          <div className="account">
            <span>
              <strong>{user.username}</strong> · {user.organization.name}
              <span className="role-chip">{isAdmin ? "Admin" : "Membre"}</span>
            </span>
            <button className="button button-quiet" onClick={() => signOut()}>Déconnexion</button>
          </div>
        )}
      </header>

      {user && (
        <nav className="main-nav" aria-label="Navigation principale">
          <NavLink to="/dashboard" onClick={feedback.clear}>Tableau de bord</NavLink>
          <NavLink to="/rooms" onClick={feedback.clear}>Salles</NavLink>
          <NavLink to="/reserve" onClick={feedback.clear}>Réserver</NavLink>
          <NavLink to="/reservations" onClick={feedback.clear}>Réservations</NavLink>
          {isAdmin && <NavLink to="/members" onClick={feedback.clear}>Équipe</NavLink>}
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
        <Route path="/" element={<Navigate to={session ? "/dashboard" : "/login"} replace />} />
        <Route
          path="/login"
          element={<GuestOnly session={session}><AuthPage mode="login" onSignIn={signIn} feedback={feedback} /></GuestOnly>}
        />
        <Route
          path="/register"
          element={<GuestOnly session={session}><AuthPage mode="register" onSignIn={signIn} feedback={feedback} /></GuestOnly>}
        />
        <Route
          path="/dashboard"
          element={<RequireAuth session={session}><DashboardPage token={token} feedback={feedback} /></RequireAuth>}
        />
        <Route
          path="/rooms"
          element={
            <RequireAuth session={session}>
              <RoomsPage
                token={token}
                user={user}
                rooms={rooms}
                loading={loadingRooms}
                onChange={loadRooms}
                feedback={feedback}
              />
            </RequireAuth>
          }
        />
        <Route
          path="/reserve"
          element={
            <RequireAuth session={session}>
              <ReservePage token={token} rooms={rooms} loading={loadingRooms} feedback={feedback} />
            </RequireAuth>
          }
        />
        <Route
          path="/reservations"
          element={
            <RequireAuth session={session}>
              <ReservationsPage token={token} isAdmin={isAdmin} feedback={feedback} />
            </RequireAuth>
          }
        />
        <Route
          path="/members"
          element={
            <RequireAuth session={session} adminOnly>
              <MembersPage token={token} feedback={feedback} />
            </RequireAuth>
          }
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
