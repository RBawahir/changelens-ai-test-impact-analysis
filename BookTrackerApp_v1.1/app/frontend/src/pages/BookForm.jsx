import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";

export default function BookForm() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const [form, setForm] = useState({
    title: "", author: "", isbn: "", genre: "", pages: "", published_year: "", cover_url: "",
  });
  const [error, setError] = useState(null);

  useEffect(() => {
    if (isEdit) {
      api.getBook(id).then((b) =>
        setForm({
          title: b.title, author: b.author, isbn: b.isbn || "", genre: b.genre || "",
          pages: b.pages || "", published_year: b.published_year || "", cover_url: b.cover_url || "",
        })
      );
    }
  }, [id, isEdit]);

  function set(field) {
    return (e) => setForm((f) => ({ ...f, [field]: e.target.value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    const payload = {
      ...form,
      pages: form.pages ? Number(form.pages) : null,
      published_year: form.published_year ? Number(form.published_year) : null,
    };
    try {
      if (isEdit) {
        await api.updateBook(id, payload);
        navigate(`/books/${id}`);
      } else {
        const created = await api.createBook(payload);
        navigate(`/books/${created.id}`);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page" data-testid="book-form-page">
      <h1>{isEdit ? "Edit Book" : "Add Book"}</h1>
      <form onSubmit={handleSubmit}>
        <label htmlFor="book-title">Title</label>
        <input id="book-title" data-testid="book-title-input" value={form.title} onChange={set("title")} required />

        <label htmlFor="book-author">Author</label>
        <input id="book-author" data-testid="book-author-input" value={form.author} onChange={set("author")} required />

        <label htmlFor="book-isbn">ISBN (10 or 13)</label>
        <input id="book-isbn" data-testid="book-isbn-input" value={form.isbn} onChange={set("isbn")} required />

        <label htmlFor="book-genre">Genre</label>
        <input id="book-genre" data-testid="book-genre-input" value={form.genre} onChange={set("genre")} />

        <label htmlFor="book-pages">Pages</label>
        <input id="book-pages" data-testid="book-pages-input" type="number" value={form.pages} onChange={set("pages")} />

        <label htmlFor="book-year">Published year</label>
        <input id="book-year" data-testid="book-year-input" type="number" value={form.published_year} onChange={set("published_year")} />

        <label htmlFor="book-cover">Cover URL</label>
        <input id="book-cover" data-testid="book-cover-input" value={form.cover_url} onChange={set("cover_url")} />

        {error && <p className="error" data-testid="book-form-error">{error}</p>}
        <button type="submit" data-testid="book-form-submit">{isEdit ? "Save changes" : "Add book"}</button>
      </form>
    </div>
  );
}
