const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

function getToken() {
  return localStorage.getItem("bt_token");
}

export function setToken(token) {
  if (token) localStorage.setItem("bt_token", token);
  else localStorage.removeItem("bt_token");
}

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });
  const isJson = res.headers.get("content-type")?.includes("application/json");
  const body = isJson ? await res.json().catch(() => null) : null;
  if (!res.ok) {
    const err = new Error(body?.message || `Request failed (${res.status})`);
    err.code = body?.code;
    err.status = res.status;
    err.details = body?.details;
    throw err;
  }
  return body;
}

export const api = {
  register: (email, password) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }),
  login: (email, password) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  listBooks: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
    return request(`/api/books?${qs.toString()}`);
  },
  getBook: (id) => request(`/api/books/${id}`),
  createBook: (payload) => request("/api/books", { method: "POST", body: JSON.stringify(payload) }),
  updateBook: (id, payload) => request(`/api/books/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteBook: (id) => request(`/api/books/${id}`, { method: "DELETE" }),
  setStatus: (id, status) => request(`/api/books/${id}/status`, { method: "POST", body: JSON.stringify({ status }) }),
  setProgress: (id, current_page) =>
    request(`/api/books/${id}/progress`, { method: "POST", body: JSON.stringify({ current_page }) }),
  setRating: (id, rating, review) =>
    request(`/api/books/${id}/rating`, { method: "POST", body: JSON.stringify({ rating, review }) }),
  addToShelf: (bookId, shelfId) => request(`/api/books/${bookId}/shelves/${shelfId}`, { method: "POST" }),
  removeFromShelf: (bookId, shelfId) => request(`/api/books/${bookId}/shelves/${shelfId}`, { method: "DELETE" }),
  setTags: (bookId, tags) => request(`/api/books/${bookId}/tags`, { method: "PUT", body: JSON.stringify({ tags }) }),
  listShelves: () => request("/api/shelves"),
  createShelf: (name) => request("/api/shelves", { method: "POST", body: JSON.stringify({ name }) }),
  deleteShelf: (id) => request(`/api/shelves/${id}`, { method: "DELETE" }),
  setGoal: (year, target_books) => request("/api/goals", { method: "PUT", body: JSON.stringify({ year, target_books }) }),
  getGoal: (year) => request(`/api/goals/${year}`),
  getStats: (year) => request(`/api/stats?year=${year}`),
  // CR-001
  listArchived: () => request("/api/books/archive?page_size=100"),
  restoreBook: (id) => request(`/api/books/${id}/restore`, { method: "POST" }),
  lendBook: (id, borrower_name, lent_on, due_on) =>
    request(`/api/books/${id}/loans`, { method: "POST", body: JSON.stringify({ borrower_name, lent_on, due_on }) }),
  returnLoan: (loanId) => request(`/api/loans/${loanId}/return`, { method: "POST" }),
  listLoans: (status = "all") => request(`/api/loans?status=${status}`),
  lentOutShelf: () => request("/api/shelves/lent-out"),
};
