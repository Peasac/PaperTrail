/** The only module that imports @react-three/fiber's Canvas. Loaded lazily by Scene3D. */
import { Suspense } from "react";
import { Canvas } from "@react-three/fiber";
import { SCENES, type SceneName } from "./registry";

interface CanvasHostProps {
  scene: SceneName;
  sceneProps: Record<string, unknown>;
  frameloop: "always" | "demand";
  dpr: [number, number];
}

export default function CanvasHost({ scene, sceneProps, frameloop, dpr }: CanvasHostProps) {
  const SceneComponent = SCENES[scene];
  return (
    <Canvas
      frameloop={frameloop}
      dpr={dpr}
      camera={{ position: [0, 1.6, 6], fov: 38 }}
      gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <Suspense fallback={null}>
        <SceneComponent {...sceneProps} />
      </Suspense>
    </Canvas>
  );
}
