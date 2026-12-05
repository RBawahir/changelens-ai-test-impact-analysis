import { useEffect, useState } from "react";
import { api } from "../api.js";
import { statusLabel } from "../status.js";

const CURRENT_YEAR = new Date().getFullYear();

export default function Stats() {
  const [year, setYear] = useState(CURRENT_YEAR);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getStats(year).then(setStats).catch((err) => setError(err.message));
  }, [year]);

  return (
    <div className="page" data-testid="stats-page">
      <h1>Stats Dashboard</h1>
      <label htmlFor="stats-year">Year</label>
      <input
        id="stats-year"
        data-testid="stats-year-input"
        type="number"
        value={year}
        onChange={(e) => setYear(Number(e.target.value))}
      />
      {error && <p className="error" data-testid="stats-error">{error}</p>}
      {stats && (
        <div data-testid="stats-summary">
          <p>
            Books finished: <strong data-testid="stats-books-finished">{stats.books_finished}</strong>
          </p>
          <p>
            Pages read: <strong data-testid="stats-pages-read">{stats.pages_read}</strong>
          </p>
          <p>
            Average rating:{" "}
            <strong data-testid="stats-average-rating">{stats.average_rating ?? "N/A"}</strong>
          </p>
          <ul data-testid="stats-status-breakdown">
            {Object.entries(stats.status_breakdown).map(([status, count]) => (
              <li key={status} data-testid={`stats-breakdown-${status}`}>
                {statusLabel(status)}: {count}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
