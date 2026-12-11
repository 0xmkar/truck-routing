import { Route, Routes } from "react-router";
import { TripPage } from "../features/trip/TripPage.tsx";

export function AppRouter() {
  return (
    <Routes>
      <Route path="/" element={<TripPage />} />
    </Routes>
  );
}
