import { useState } from "react";
import { Link } from "react-router-dom";

import { apiRequest } from "../api.js";

const emptyForm = { username: "", password: "" };

export default function AuthPage({ mode, onSignIn, feedback }) {
  const [form, setForm] = useState(emptyForm);
  const isLogin = mode === "login";

  async function submit(event) {
    event.preventDefault();
    feedback.clear();
    try {
      const data = await apiRequest(isLogin ? "auth/login/" : "auth/register/", {
        method: "POST",
        body: JSON.stringify(form),
      });
      onSignIn({ token: data.token, username: data.username || form.username });
    } catch (cause) {
      feedback.showError(cause.message);
    }
  }

  return (
    <section className="auth-card card">
      <div className="section-heading">
        <div>
          <p className="eyebrow">VOTRE ESPACE</p>
          <h2>{isLogin ? "Bon retour." : "Créer un compte."}</h2>
        </div>
        <div className="mode-switch" aria-label="Mode d’authentification">
          <Link className={isLogin ? "selected" : ""} to="/login" onClick={feedback.clear}>
            Connexion
          </Link>
          <Link className={isLogin ? "" : "selected"} to="/register" onClick={feedback.clear}>
            Inscription
          </Link>
        </div>
      </div>
      <form className="form-grid" onSubmit={submit}>
        <label>
          Nom d’utilisateur
          <input
            autoComplete="username"
            required
            value={form.username}
            onChange={(event) => setForm({ ...form, username: event.target.value })}
          />
        </label>
        <label>
          Mot de passe
          <input
            type="password"
            autoComplete={isLogin ? "current-password" : "new-password"}
            minLength={8}
            required
            value={form.password}
            onChange={(event) => setForm({ ...form, password: event.target.value })}
          />
          {!isLogin && <small>8 caractères minimum.</small>}
        </label>
        <button className="button button-primary" type="submit">
          {isLogin ? "Se connecter" : "Créer mon compte"} <span aria-hidden="true">→</span>
        </button>
      </form>
    </section>
  );
}
