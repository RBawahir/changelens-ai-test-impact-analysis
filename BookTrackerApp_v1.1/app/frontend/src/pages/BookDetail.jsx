import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { TERMINAL, TRANSITIONS, statusLabel } from "../status.js";

function today() {
  return new Date().toISOString().slice(0, 10);
}

export default function BookDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [book, setBook] = useState(null);
  const [shelves, setShelves] = useState([]);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState("");

  // Visible confirmation after a successful save (it disappears after 3 seconds).
  function flashSaved(what) {
    setSaved(what);
    setTimeout(() => setSaved((cur) => (cur === what ? "" : cur)), 3000);
  }
  const [tagInput, setTagInput] = useState("");
  const [currentPage, setCurrentPage] = useState("");
  const [rating, setRating] = useState("");
  const [review, setReview] = useState("");
  const [borrower, setBorrower] = useState("");
  const [lentOn, setLentOn] = useState(today());
  const [dueOn, setDueOn] = useState("");

  async function load() {
    try {
      const b = await api.getBook(id);
      setBook(b);
      setTagInput(b.tags.join(", "));
      setCurrentPage(b.current_page ?? "");
      setRating(b.rating ?? "");
      setReview(b.review ?? "");
      setShelves(await api.listShelves());
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function handleStatus(newStatus) {
    setError(null);
    try {
      setBook(await api.setStatus(id, newStatus));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleProgress(e) {
    e.preventDefault();
    setError(null);
    try {
      setBook(await api.setProgress(id, Number(currentPage)));
      flashSaved("progress");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRating(e) {
    e.preventDefault();
    setError(null);
    try {
      setBook(await api.setRating(id, rating ? Number(rating) : null, review));
      flashSaved("rating");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleTags(e) {
    e.preventDefault();
    const tags = tagInput.split(",").map((t) => t.trim()).filter(Boolean);
    setError(null);
    try {
      setBook(await api.setTags(id, tags));
      flashSaved("tags");
    } catch (err) {
      setError(err.message);
    }
  }

  async function toggleShelf(shelfId) {
    const onShelf = book.shelf_ids.includes(shelfId);
    setError(null);
    try {
      setBook(onShelf ? await api.removeFromShelf(id, shelfId) : await api.addToShelf(id, shelfId));
      flashSaved("shelves");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleLend(e) {
    e.preventDefault();
    setError(null);
    try {
      await api.lendBook(id, borrower, lentOn, dueOn);
      setBorrower("");
      setBook(await api.getBook(id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleReturn() {
    setError(null);
    try {
      await api.returnLoan(book.current_loan.id);
      setBook(await api.getBook(id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete() {
    try {
      await api.deleteBook(id);
      navigate("/");
    } catch (err) {
      setError(err.message);
    }
  }

  if (!book) return <div className="page">{error || "Loading..."}</div>;

  const canRate = TERMINAL.includes(book.status);

  return (
    <div className="page" data-testid="book-detail-page">
      <h1 data-testid="book-detail-title">{book.title}</h1>
      <p data-testid="book-detail-author">by {book.author}</p>
      <p>
        Status: <strong data-testid="book-detail-status">{statusLabel(book.status)}</strong>
      </p>
      {error && <p className="error" data-testid="book-detail-error">{error}</p>}

      <div className="actions">
        {TRANSITIONS[book.status].map((next) => (
          <button key={next} data-testid={`status-to-${next}`} onClick={() => handleStatus(next)}>
            Mark as {statusLabel(next)}
          </button>
        ))}
        <Link to={`/books/${id}/edit`} data-testid="edit-book-link">Edit</Link>
        <button data-testid="delete-book-button" onClick={handleDelete}>Delete (move to Archive)</button>
      </div>

      {book.status === "reading" && (
        <form onSubmit={handleProgress} className="inline-form">
          <label htmlFor="current-page">Current page</label>
          <input
            id="current-page"
            data-testid="current-page-input"
            type="number"
            value={currentPage}
            onChange={(e) => setCurrentPage(e.target.value)}
          />
          <button type="submit" data-testid="save-progress">Save progress</button>
          {saved === "progress" && <span className="saved" data-testid="saved-progress">Saved</span>}
          {book.percent_complete != null && (
            <span data-testid="percent-complete"> {book.percent_complete}% complete</span>
          )}
        </form>
      )}

      {canRate && (
        <form onSubmit={handleRating} className="inline-form">
          <label htmlFor="rating-input">Rating (0.5-5, half stars)</label>
          <input
            id="rating-input"
            data-testid="rating-input"
            type="number"
            min="0.5"
            max="5"
            step="0.5"
            value={rating}
            onChange={(e) => setRating(e.target.value)}
          />
          <label htmlFor="review-input">Review</label>
          <textarea
            id="review-input"
            data-testid="review-input"
            value={review}
            onChange={(e) => setReview(e.target.value)}
          />
          <button type="submit" data-testid="save-rating">Save rating/review</button>
          {saved === "rating" && <span className="saved" data-testid="saved-rating">Saved</span>}
          {book.rating != null && <span data-testid="rating-display"> {book.rating} stars</span>}
        </form>
      )}

      <div data-testid="loan-section">
        <h2>Lending</h2>
        {book.current_loan ? (
          <p data-testid="current-loan">
            Lent to <strong>{book.current_loan.borrower_name}</strong> on {book.current_loan.lent_on}, due back{" "}
            {book.current_loan.due_on}
            {book.current_loan.overdue && <span className="error" data-testid="loan-overdue"> (overdue)</span>}{" "}
            <button data-testid="return-loan" onClick={handleReturn}>Mark returned</button>
          </p>
        ) : (
          <form onSubmit={handleLend} className="inline-form">
            <label htmlFor="borrower">Lend to</label>
            <input id="borrower" data-testid="loan-borrower" value={borrower} onChange={(e) => setBorrower(e.target.value)} />
            <label htmlFor="lent-on">Lent on</label>
            <input id="lent-on" type="date" data-testid="loan-lent-on" value={lentOn} onChange={(e) => setLentOn(e.target.value)} />
            <label htmlFor="due-on">Due back</label>
            <input id="due-on" type="date" data-testid="loan-due-on" value={dueOn} onChange={(e) => setDueOn(e.target.value)} />
            <button type="submit" data-testid="lend-book">Record loan</button>
          </form>
        )}
      </div>

      <form onSubmit={handleTags} className="inline-form">
        <label htmlFor="tags-input">Tags (comma-separated)</label>
        <input id="tags-input" data-testid="tags-input" value={tagInput} onChange={(e) => setTagInput(e.target.value)} />
        <button type="submit" data-testid="save-tags">Save tags</button>
          {saved === "tags" && <span className="saved" data-testid="saved-tags">Saved</span>}
      </form>

      <div data-testid="shelves-section">
        <h2>Shelves {saved === "shelves" && <span className="saved" data-testid="saved-shelves">Saved</span>}</h2>
        {shelves.map((s) => (
          <label key={s.id} data-testid={`shelf-toggle-label-${s.id}`}>
            <input
              type="checkbox"
              data-testid={`shelf-toggle-${s.id}`}
              checked={book.shelf_ids.includes(s.id)}
              onChange={() => toggleShelf(s.id)}
            />
            {s.name}
          </label>
        ))}
      </div>
    </div>
  );
}
