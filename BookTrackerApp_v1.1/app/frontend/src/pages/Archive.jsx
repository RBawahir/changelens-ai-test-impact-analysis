import { useEffect, useState } from "react";
import { api } from "../api.js";
import { statusLabel } from "../status.js";

// CR-001 CHG-05: archived (deleted) books can be restored unchanged.
export default function Archive() {
  const [items, setItems] = useState([]);
  const [error, setError] = useState(null);

  async function load() {
    try {
      setItems((await api.listArchived()).items);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function restore(id) {
    setError(null);
    try {
      await api.restoreBook(id);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page" data-testid="archive-page">
      <h1>Archive</h1>
      <p>Deleted books are kept here. Restoring a book brings it back exactly as it was.</p>
      {error && <p className="error" data-testid="archive-error">{error}</p>}
      <ul data-testid="archive-list">
        {items.length === 0 && <li data-testid="archive-empty">The archive is empty.</li>}
        {items.map((b) => (
          <li key={b.id} data-testid={`archived-row-${b.id}`}>
            {b.title} — {b.author} <span className="badge">{statusLabel(b.status)}</span>{" "}
            <button data-testid={`restore-${b.id}`} onClick={() => restore(b.id)}>Restore</button>
          </li>
        ))}
      </ul>
    </div>
  );
}
