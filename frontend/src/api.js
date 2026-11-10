// Every call goes through the API gateway: <gateway>/api/<service>/<path>.
// In production VITE_API_URL is the API Management URL; locally it is empty and
// the Vite dev server proxies /api/<service> to each microservice (vite.config.js).
const API_URL = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

let onUnauthorized = () => {};

export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

function formatError(data, fallback) {
  if (!data) return fallback;
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(String).join(" ");
  if (typeof data === "object") {
    return Object.entries(data)
      .map(([field, messages]) => {
        const text = Array.isArray(messages) ? messages.join(" ") : String(messages);
        return field === "non_field_errors" || field === "detail"
          ? text
          : `${field}: ${text}`;
      })
      .join(" ");
  }
  return fallback;
}

export async function apiRequest(service, path, { token, ...options } = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response;
  try {
    response = await fetch(`${API_URL}/api/${service}/${path}`, { ...options, headers });
  } catch {
    throw new Error("API inaccessible. Vérifiez la connexion et l’URL de l’API.");
  }

  if (response.status === 401 && token) {
    onUnauthorized();
    throw new Error("Session expirée, reconnectez-vous.");
  }
  if (response.status === 204) return null;

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(`Réponse API invalide (HTTP ${response.status}).`);
  }

  if (!response.ok) {
    throw new Error(formatError(data, `Erreur API (HTTP ${response.status}).`));
  }
  return data;
}
