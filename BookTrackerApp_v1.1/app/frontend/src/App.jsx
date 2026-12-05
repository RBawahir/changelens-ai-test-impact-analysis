import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext.jsx";
import NavBar from "./components/NavBar.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Library from "./pages/Library.jsx";
import BookForm from "./pages/BookForm.jsx";
import BookDetail from "./pages/BookDetail.jsx";
import Shelves from "./pages/Shelves.jsx";
import Goal from "./pages/Goal.jsx";
import Stats from "./pages/Stats.jsx";
import Archive from "./pages/Archive.jsx";
import Loans from "./pages/Loans.jsx";

function Protected({ children }) {
  const { loggedIn } = useAuth();
  if (!loggedIn) return <Navigate to="/login" replace />;
  return children;
}

function Shell() {
  return (
    <>
      <NavBar />
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/" element={<Protected><Library /></Protected>} />
        <Route path="/books/new" element={<Protected><BookForm /></Protected>} />
        <Route path="/books/:id" element={<Protected><BookDetail /></Protected>} />
        <Route path="/books/:id/edit" element={<Protected><BookForm /></Protected>} />
        <Route path="/shelves" element={<Protected><Shelves /></Protected>} />
        <Route path="/goal" element={<Protected><Goal /></Protected>} />
        <Route path="/stats" element={<Protected><Stats /></Protected>} />
        <Route path="/archive" element={<Protected><Archive /></Protected>} />
        <Route path="/loans" element={<Protected><Loans /></Protected>} />
      </Routes>
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}
