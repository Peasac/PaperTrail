import { useEffect } from "react";
import { useThree } from "@react-three/fiber";
import type { PerspectiveCamera } from "three";

/**
 * Move the camera back far enough that an object `width` wide (and `height` tall)
 * fits the tile, whatever its aspect ratio (hero tiles are portrait on desktop,
 * landscape on phones).
 */
export function useFitCamera(width: number, height: number, y = 1.4, margin = 1.15) {
  const { camera, size } = useThree();
  useEffect(() => {
    const cam = camera as PerspectiveCamera;
    const aspect = size.width / Math.max(1, size.height);
    const tan = Math.tan(((cam.fov ?? 38) * Math.PI) / 360);
    const dist = Math.max((width * margin) / (2 * tan * aspect), (height * margin) / (2 * tan));
    cam.position.set(0, y, dist);
    cam.lookAt(0, 0, 0);
    cam.updateProjectionMatrix();
  }, [camera, size.width, size.height, width, height, y, margin]);
}
