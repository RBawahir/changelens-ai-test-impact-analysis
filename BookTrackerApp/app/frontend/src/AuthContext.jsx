import { createContext, useContext, useState } from "react";
import { setToken } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [loggedIn, setLoggedIn] = useState(!!localStorage.getItem("bt_token"));

  function login(token) {
    setToken(token);
    setLoggedIn(true);
  }
  function logout() {
    setToken(null);
    setLoggedIn(false);
  }

  return (
    <AuthContext.Provider value={{ loggedIn, login, logout }}>{children}</AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
