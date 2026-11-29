import { Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "@/auth/AuthProvider";
import { AppShell } from "@/components/AppShell";
import { LoadingTile } from "@/components/States";
import { SCREENS, homeFor, type Screen } from "@/routes";
import LoginPage from "@/pages/Login";
import NoticePage from "@/pages/Notice";
import NotFoundPage from "@/pages/NotFound";
import TiplinePage from "@/pages/Tipline";
import ScenePreview from "@/pages/ScenePreview";

function Guard({ screen }: { screen: Screen }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (!screen.roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  const page = (
    <Suspense fallback={<LoadingTile label={`Loading ${screen.label}`} className="m-3 h-64" />}>
      <screen.Page />
    </Suspense>
  );
  return screen.bare ? page : <AppShell>{page}</AppShell>;
}

function Home() {
  const { user } = useAuth();
  return <Navigate to={user ? homeFor(user.role) : "/login"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/notice" element={<NoticePage />} />
      <Route path="/tip" element={<TiplinePage />} />
      {import.meta.env.DEV && <Route path="/__scene/:name" element={<ScenePreview />} />}
      {SCREENS.map((s) => (
        <Route key={s.path} path={s.path} element={<Guard screen={s} />} />
      ))}
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
