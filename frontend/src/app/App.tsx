import { BrowserRouter } from "react-router";
import { AppRouter } from "./router.tsx";

export function App() {
  return (
    <BrowserRouter>
      <main className="relative h-dvh overflow-hidden bg-canvas text-ink">
        <AppRouter />
      </main>
    </BrowserRouter>
  );
}
