import { useCallback, useEffect, useState } from "react";

import { apiRequest } from "../api.js";

const emptyMember = { username: "", password: "", role: "member" };

export default function MembersPage({ token, feedback }) {
  const [members, setMembers] = useState([]);
  const [form, setForm] = useState(emptyMember);

  const load = useCallback(async () => {
    setMembers(await apiRequest("identity", "users/", { token }));
  }, [token]);

  useEffect(() => {
    load().catch((cause) => feedback.showError(cause.message));
    // feedback is recreated each render; only reload when the token changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load]);

  async function addMember(event) {
    event.preventDefault();
    feedback.clear();
    try {
      await apiRequest("identity", "users/", { token, method: "POST", body: JSON.stringify(form) });
      setForm(emptyMember);
      await load();
      feedback.showNotice("Compte créé. Transmettez ses identifiants à votre collègue.");
    } catch (cause) {
      feedback.showError(cause.message);
    }
  }

  return (
    <div className="page-stack">
      <section className="card page-card rooms-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">ADMINISTRATION</p>
            <h2>Équipe</h2>
          </div>
          <span className="count-badge">{members.length}</span>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr><th>Utilisateur</th><th>Rôle</th></tr>
            </thead>
            <tbody>
              {members.map((member) => (
                <tr key={member.id}>
                  <td>{member.username}</td>
                  <td>{member.role === "admin" ? "Administrateur" : "Membre"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card page-card booking-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">NOUVEAU COMPTE</p>
            <h2>Ajouter un collègue</h2>
          </div>
        </div>
        <form className="form-grid" onSubmit={addMember}>
          <label>
            Nom d’utilisateur
            <input
              required
              autoComplete="off"
              value={form.username}
              onChange={(event) => setForm({ ...form, username: event.target.value })}
            />
          </label>
          <div className="time-fields">
            <label>
              Mot de passe provisoire
              <input
                type="password"
                autoComplete="new-password"
                minLength={8}
                required
                value={form.password}
                onChange={(event) => setForm({ ...form, password: event.target.value })}
              />
            </label>
            <label>
              Rôle
              <select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>
                <option value="member">Membre</option>
                <option value="admin">Administrateur</option>
              </select>
            </label>
          </div>
          <button className="button button-primary" type="submit">
            Créer le compte <span aria-hidden="true">→</span>
          </button>
        </form>
      </section>
    </div>
  );
}
