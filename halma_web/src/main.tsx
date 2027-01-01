import "@fontsource-variable/jost/wght.css";
import "./styles.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Link } from "react-router";
import { RouterProvider } from "react-router/dom";
import { GamePage } from "./pages/GamePage";
import { SetupPage } from "./pages/SetupPage";

const router = createBrowserRouter([
  { path: "/", Component: SetupPage },
  { path: "/games/:id", Component: GamePage },
  {
    path: "*",
    element: (
      <main className="message">
        <h1>Nothing here</h1>
        <Link to="/" className="primary">
          New game
        </Link>
      </main>
    ),
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
