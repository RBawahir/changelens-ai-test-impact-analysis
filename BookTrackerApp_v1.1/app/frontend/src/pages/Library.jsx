import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { statusLabel } from "../status.js";

export default function Library() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("date_added");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null); // null until the first response arrives
  const [error, setError] = useState(null);

  async function load() {
    try {
      const res = await api.listBooks({ q, status, sort, page, page_size: 25 });
      setData(res);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, status, sort, page]);

  return (
    <div className="page" data-testid="library-page">
      <h1>My Library</h1>
      <div className="toolbar">
        <input
          data-testid="search-input"
          placeholder="Search title/author/ISBN"
          value={q}
          onChange={(e) => {
            setPage(1);
            setQ(e.target.value);
          }}
        />
        <select
          data-testid="filter-status"
          value={status}
          onChange={(e) => {
            setPage(1);
            setStatus(e.target.value);
          }}
        >
          <option value="">All statuses</option>
          <option value="want_to_read">Want to Read</option>
          <option value="reading">Reading</option>
          <option value="paused">Paused</option>
          <option value="finished">Finished</option>
          <option value="did_not_finish">Did Not Finish</option>
        </select>
        <select data-testid="sort-select" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="date_added">Date added</option>
          <option value="title">Title</option>
          <option value="author">Author</option>
          <option value="date_finished">Date finished</option>
          <option value="rating">Rating</option>
        </select>
      </div>
      {error && <p className="error" data-testid="library-error">{error}</p>}
      <ul className="book-list" data-testid="book-list">
        {(data ? data.items : []).map((b) => (
          <li key={b.id} data-testid={`book-row-${b.id}`}>
            <Link to={`/books/${b.id}`} data-testid={`book-link-${b.id}`}>
              {b.title} — {b.author}
            </Link>{" "}
            <span className="badge" data-testid={`book-status-${b.id}`}>{statusLabel(b.status)}</span>
            {b.current_loan && <span className="badge" data-testid={`book-lent-${b.id}`}> Lent out</span>}
          </li>
        ))}
      </ul>
      {!data && !error && <p data-testid="library-loading">Loading...</p>}
      {data && (
        <div className="pagination" data-testid="pagination">
          <button
            data-testid="page-prev"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            Prev
          </button>
          <span data-testid="page-info">
            Page {data.page} of {data.total_pages} ({data.total_count} books)
          </span>
          <button
            data-testid="page-next"
            disabled={page >= data.total_pages}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
