// Talks to the backend. Every other file goes through here.
let token = localStorage.getItem("quickkart_token") || "";
let onSessionEnd = () => {};

export const isLoggedIn = () => Boolean(token);
export const whenSessionEnds = callback => { onSessionEnd = callback; };

export function setToken(value) {
  token = value || "";
  if (token) localStorage.setItem("quickkart_token", token);
  else localStorage.removeItem("quickkart_token");
}

export class ApiError extends Error {
  constructor(message, status, fields = {}) {
    super(message);
    this.status = status;
    this.fields = fields; // {field name: message} for form errors
  }
}

// Plain words for the two length checks; other messages are already readable
function wording({ type, ctx, msg }) {
  if (type === "string_too_short") return ctx.min_length > 1 ? `Use at least ${ctx.min_length} characters` : "Please fill this in";
  if (type === "string_too_long") return `Use at most ${ctx.max_length} characters`;
  return msg.replace(/^Value error, /, "");
}

function readError(data, status) {
  if (!Array.isArray(data?.detail)) return new ApiError(data?.detail || `Request failed (${status})`, status);
  const fields = {};
  for (const problem of data.detail) fields[problem.loc.at(-1)] = wording(problem);
  return new ApiError(Object.values(fields).join(". "), status, fields);
}

// Returns {data, total}. `total` is the number of all matches when the answer is one page of a list.
export async function request(path, { method = "GET", body, headers = {}, signal } = {}) {
  const sentToken = token;
  const options = { method, signal, headers: { ...headers } };
  if (sentToken) options.headers.Authorization = `Bearer ${sentToken}`;
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("Could not reach QuickKart. Check your connection and try again.", 0);
  }
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (response.ok) return { data, total: Number(response.headers.get("X-Total-Count") ?? 0) };
  if (response.status === 401 && sentToken && sentToken === token) {
    setToken("");
    onSessionEnd();
    throw new ApiError("Your session ended. Please log in again.", 401);
  }
  throw readError(data, response.status);
}

export const get = async (path, options) => (await request(path, options)).data;
export const send = async (method, path, body, headers) => (await request(path, { method, body, headers })).data;
