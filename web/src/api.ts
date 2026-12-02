const base = import.meta.env.VITE_API_URL || "/api";
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${base}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      "Content-Type": "application/json",
      ...(sessionStorage.getItem("token")
        ? { Authorization: `Bearer ${sessionStorage.getItem("token")}` }
        : {}),
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: response.statusText }));
    if (response.status === 401 && path !== "/auth/token")
      window.dispatchEvent(new Event("session-expired"));
    throw new Error(
      typeof error.detail === "string" ? error.detail : "Request failed",
    );
  }
  return response.json() as Promise<T>;
}
