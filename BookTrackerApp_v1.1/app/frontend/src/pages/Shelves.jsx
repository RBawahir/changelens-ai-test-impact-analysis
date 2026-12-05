import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

export default function Shelves() {
  const [shelves, setShelves] = useState([]);
  const [lentOut, setLentOut] = useState([]);
  const [name, setName] = useState("");
  const [error, setError] = useState(null);

  async function load() {
    setShelves(await api.listShelves());
    setLentOut(await api.lentOutShelf());
  }

  useEffect(() => {
    load();
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError(null);
    try {
      await api.createShelf(name);
      setName("");
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    await api.deleteShelf(id);
    await load();
  }

  return (
    <div className="page" data-testid="shelves-page">
      <h1>Shelves</h1>
      <form onSubmit={handleCreate}>
        <label htmlFor="new-shelf-name">New shelf name</label>
        <input
          id="new-shelf-name"
          data-testid="new-shelf-input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
        <button type="submit" data-testid="create-shelf-button">Create shelf</button>
      </form>
      {error && <p className="error" data-testid="shelves-error">{error}</p>}
      <ul data-testid="shelf-list">
        {shelves.map((s) => (
          <li key={s.id} data-testid={`shelf-row-${s.id}`}>
            {s.name} ({s.book_count} books){" "}
            <button data-testid={`delete-shelf-${s.id}`} onClick={() => handleDelete(s.id)}>
              Delete
            </button>
          </li>
        ))}
      </ul>
      <h2>Lent Out <span className="muted">(automatic)</span></h2>
      <ul data-testid="lent-out-shelf">
        {lentOut.length === 0 && <li data-testid="lent-out-empty">No books are lent out.</li>}
        {lentOut.map((b) => (
          <li key={b.id} data-testid={`lent-out-${b.id}`}>
            <Link to={`/books/${b.id}`}>{b.title}</Link> — with {b.current_loan.borrower_name}, due {b.current_loan.due_on}
          </li>
        ))}
      </ul>
    </div>
  );
}
