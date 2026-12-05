import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext.jsx";

export default function NavBar() {
  const { loggedIn, logout } = useAuth();
  const navigate = useNavigate();

  if (!loggedIn) return null;

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <nav className="navbar" data-testid="navbar">
      <Link to="/" data-testid="nav-library">Library</Link>
      <Link to="/books/new" data-testid="nav-add-book">Add Book</Link>
      <Link to="/shelves" data-testid="nav-shelves">Shelves</Link>
      <Link to="/loans" data-testid="nav-loans">Loans</Link>
      <Link to="/archive" data-testid="nav-archive">Archive</Link>
      <Link to="/goal" data-testid="nav-goal">Reading Goal</Link>
      <Link to="/stats" data-testid="nav-stats">Stats</Link>
      <button onClick={handleLogout} data-testid="nav-logout">Log out</button>
    </nav>
  );
}
