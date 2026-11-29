/** The only module that imports @react-three/fiber's Canvas. Loaded lazily by Scene3D. */
import { Suspense } from "react";
import { Canvas } from "@react-three/fiber";
import { ISO_SCENES, SCENES, type SceneName } from "./registry";

interface CanvasHostProps {
  scene: SceneName;
  sceneProps: Record<string, unknown>;
  frameloop: "always" | "demand";
  dpr: [number, number];
}

export default function CanvasHost({ scene, sceneProps, frameloop, dpr }: CanvasHostProps) {
  const SceneComponent = SCENES[scene];
  const iso = ISO_SCENES.has(scene);
  return (
    <Canvas
      key={iso ? "iso" : "persp"}
      frameloop={frameloop}
      dpr={dpr}
      orthographic={iso}
      shadows={iso ? "soft" : undefined}
      camera={
        iso ? { position: [20, 16, 20], near: 0.1, far: 200 } : { position: [0, 1.6, 6], fov: 38 }
      }
      gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <Suspense fallback={null}>
        <SceneComponent {...sceneProps} />
      </Suspense>
    </Canvas>
  );
}
