import { Truck } from "lucide-react";
import { BrowserRouter } from "react-router";
import { AppRouter } from "./router.tsx";

export function App() {
  return (
    <BrowserRouter>
      <div className="min-h-dvh bg-canvas text-ink">
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-4 sm:px-6">
            <Truck className="size-6 text-primary" aria-hidden="true" />
            <p className="text-sm font-semibold text-primary">Truck routing</p>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6">
          <AppRouter />
        </main>
      </div>
    </BrowserRouter>
  );
}
