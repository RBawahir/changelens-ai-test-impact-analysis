import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

// CR-001 CHG-07..CHG-09: loans, overdue list, mark returned.
export default function Loans() {
  const [filter, setFilter] = useState("open");
  const [loans, setLoans] = useState([]);
  const [error, setError] = useState(null);

  async function load() {
    try {
      setLoans(await api.listLoans(filter));
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  async function markReturned(id) {
    setError(null);
    try {
      await api.returnLoan(id);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page" data-testid="loans-page">
      <h1>Loans</h1>
      <select data-testid="loan-filter" value={filter} onChange={(e) => setFilter(e.target.value)}>
        <option value="open">Currently lent out</option>
        <option value="overdue">Overdue</option>
        <option value="returned">Returned</option>
        <option value="all">All</option>
      </select>
      {error && <p className="error" data-testid="loans-error">{error}</p>}
      <ul data-testid="loan-list">
        {loans.length === 0 && <li data-testid="loans-empty">No loans.</li>}
        {loans.map((l) => (
          <li key={l.id} data-testid={`loan-row-${l.id}`}>
            <Link to={`/books/${l.book_id}`}>{l.book_title}</Link> — {l.borrower_name}, lent {l.lent_on}, due {l.due_on}
            {l.overdue && <strong className="error" data-testid={`loan-overdue-${l.id}`}> overdue</strong>}
            {l.returned_on ? (
              <span> (returned {l.returned_on})</span>
            ) : (
              <button data-testid={`loan-return-${l.id}`} onClick={() => markReturned(l.id)}>Mark returned</button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
