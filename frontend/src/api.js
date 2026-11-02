const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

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

export async function apiRequest(path, { token, ...options } = {}) {
  if (!API_URL) {
    throw new Error("VITE_API_URL n’est pas configurée. Consultez le fichier .env.example.");
  }

  const headers = new Headers(options.headers || {});
  if (options.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Token ${token}`);

  let response;
  try {
    response = await fetch(`${API_URL}/api/${path}`, { ...options, headers });
  } catch {
    throw new Error("API inaccessible. Vérifiez la connexion et l’URL de l’API.");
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
