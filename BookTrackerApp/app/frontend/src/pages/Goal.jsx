import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

const CURRENT_YEAR = new Date().getFullYear();

export default function Goal() {
  const [year, setYear] = useState(CURRENT_YEAR);
  const [target, setTarget] = useState("");
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(false);
  // The initial GET can resolve after the user has already started typing a
  // new target (slow network, or just a fast typist/test) -- without this
  // guard that late response would silently clobber what they typed.
  const dirtyRef = useRef(false);
  // Two overlapping GETs for the same resource can resolve out of order (the
  // mount's initial fetch can still be in flight when a post-save refetch
  // both fire and the mount's *older* request happens to land *last*,
  // silently overwriting the fresher data with stale data). Guard against
  // that by only applying a response if it's still the most recently
  // *issued* request, not just the most recently *resolved* one.
  const requestIdRef = useRef(0);

  async function load(y) {
    const requestId = ++requestIdRef.current;
    const p = await api.getGoal(y);
    if (requestId !== requestIdRef.current) return; // a newer request has since been issued
    setProgress(p);
    if (p.target_books && !dirtyRef.current) setTarget(p.target_books);
  }

  useEffect(() => {
    dirtyRef.current = false;
    load(year);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [year]);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    try {
      await api.setGoal(year, Number(target));
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
      dirtyRef.current = false; // the just-saved value is now the source of truth again
      await load(year);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page" data-testid="goal-page">
      <h1>Yearly Reading Goal</h1>
      <label htmlFor="goal-year">Year</label>
      <input
        id="goal-year"
        data-testid="goal-year-input"
        type="number"
        value={year}
        onChange={(e) => setYear(Number(e.target.value))}
      />
      <form onSubmit={handleSubmit}>
        <label htmlFor="goal-target">Target books</label>
        <input
          id="goal-target"
          data-testid="goal-target-input"
          type="number"
          min="1"
          max="1000"
          value={target}
          onChange={(e) => {
            dirtyRef.current = true;
            setTarget(e.target.value);
          }}
          required
        />
        <button type="submit" data-testid="goal-save-button">Save goal</button>
        {saved && <span className="saved" data-testid="saved-goal">Saved</span>}
      </form>
      {error && <p className="error" data-testid="goal-error">{error}</p>}
      {progress && (
        <div data-testid="goal-progress">
          {progress.goal_set ? (
            <p>
              <span data-testid="goal-books-read">{progress.books_read}</span> of{" "}
              <span data-testid="goal-target-books">{progress.target_books}</span> books (
              <span data-testid="goal-percent">{progress.percent_complete}</span>%)
            </p>
          ) : (
            <p data-testid="goal-not-set">No goal set for {year} yet.</p>
          )}
        </div>
      )}
    </div>
  );
}
