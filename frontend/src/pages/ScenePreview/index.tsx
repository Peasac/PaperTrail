/**
 * Development only: one hero scene alone on a plain ground, for checking scenes and
 * rendering their still images (`/__scene/<name>?w=..&h=..&ground=%23EFE9E1`).
 */
import { useEffect } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { Scene3D } from "@/components/Scene3D";
import { SCENES, type SceneName } from "@/scenes/registry";

export default function ScenePreview() {
  const { name = "world" } = useParams();
  const [q] = useSearchParams();
  const ground = q.get("ground") ?? "transparent";
  const raw = q.get("props");
  const props = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
  useEffect(() => {
    const prev = document.body.style.background;
    document.body.style.background = ground;
    return () => {
      document.body.style.background = prev;
    };
  }, [ground]);
  if (!(name in SCENES)) return <p className="p-6">No scene {name}</p>;
  return (
    <div
      style={{
        width: q.get("w") ? Number(q.get("w")) : "100vw",
        height: q.get("h") ? Number(q.get("h")) : "100vh",
        background: ground,
      }}
      className="relative"
    >
      <Scene3D scene={name as SceneName} props={props} label={name} fallback={null} />
    </div>
  );
}
