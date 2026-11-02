import { Link } from "react-router-dom";

export default function RoomsPage({ rooms, loading }) {
  return (
    <section className="card page-card rooms-card">
      <div className="section-heading">
        <div>
          <p className="eyebrow">NOS ESPACES</p>
          <h2>Salles disponibles</h2>
        </div>
        <span className="count-badge">{rooms.length}</span>
      </div>
      {loading ? (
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
              <Link className="button button-quiet" to={`/reserve?room=${room.id}`}>Réserver</Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
