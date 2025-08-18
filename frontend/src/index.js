import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App"; // Now this works

// Render App into root div
const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(<App />);
