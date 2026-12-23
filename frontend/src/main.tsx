// Browser entry point: mounts the <App /> component into the <div id="root"> in index.html.
// StrictMode only adds extra checks during development.
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
