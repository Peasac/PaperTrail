/**
 * The isometric stage every hero scene stands on: an orthographic camera at the true
 * isometric angle (35.26° down, 45° round), soft paper light with one shadow-casting
 * key light, a contact shadow, and a zoom that fits the diorama to whatever shape the
 * tile has. Scenes only place props inside it.
 */
import { useEffect, type ReactNode } from "react";
import { useThree } from "@react-three/fiber";
import { ContactShadows } from "@react-three/drei";
import * as THREE from "three";
import { C } from "../materials";

interface Props {
  /** world-space footprint the diorama occupies: width (x), depth (z), height (y) */
  size: [number, number, number];
  children: ReactNode;
  /** extra room around the diorama, as a fraction */
  margin?: number;
  /** lift the view centre (world units), for tall dioramas */
  centerY?: number;
  shadow?: boolean;
}

const DIR = new THREE.Vector3(1, 0.82, 1).normalize(); // a touch flatter than 1,1,1: reads better on wide tiles

function useIsoCamera(size: [number, number, number], margin: number, centerY: number) {
  const { camera, size: view, set, invalidate } = useThree();
  useEffect(() => {
    let cam = camera as THREE.OrthographicCamera;
    if (!(cam as THREE.OrthographicCamera).isOrthographicCamera) {
      cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
      set({ camera: cam });
    }
    const target = new THREE.Vector3(0, centerY, 0);
    cam.position.copy(target).addScaledVector(DIR, 40);
    cam.up.set(0, 1, 0);
    cam.lookAt(target);
    cam.updateMatrixWorld();
    // project the box corners into camera space to find the extent on screen
    const [w, d, h] = size;
    const inv = cam.matrixWorldInverse;
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const x of [-w / 2, w / 2])
      for (const y of [0, h])
        for (const z of [-d / 2, d / 2]) {
          const p = new THREE.Vector3(x, y, z).applyMatrix4(inv);
          minX = Math.min(minX, p.x);
          maxX = Math.max(maxX, p.x);
          minY = Math.min(minY, p.y);
          maxY = Math.max(maxY, p.y);
        }
    const ew = (maxX - minX) * (1 + margin);
    const eh = (maxY - minY) * (1 + margin);
    const aspect = view.width / Math.max(1, view.height);
    const halfH = Math.max(eh / 2, ew / 2 / aspect);
    cam.left = -halfH * aspect;
    cam.right = halfH * aspect;
    cam.top = halfH + (maxY + minY) / 2;
    cam.bottom = -halfH + (maxY + minY) / 2;
    cam.near = 0.1;
    cam.far = 200;
    cam.zoom = 1;
    cam.updateProjectionMatrix();
    invalidate(); // on-demand frames (reduced motion) must redraw with the fitted camera
  }, [camera, set, invalidate, view.width, view.height, size, margin, centerY]);
}

export function IsoStage({ size, children, margin = 0.12, centerY = 0, shadow = true }: Props) {
  useIsoCamera(size, margin, centerY);
  const [w, d] = size;
  return (
    <>
      <hemisphereLight args={[C.paper50, C.mist, 1.15]} />
      <directionalLight
        position={[-6, 12, 8]}
        intensity={1.6}
        color={C.paper50}
        castShadow={shadow}
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0004}
        shadow-camera-left={-w}
        shadow-camera-right={w}
        shadow-camera-top={d}
        shadow-camera-bottom={-d}
      />
      <directionalLight position={[8, 4, -6]} intensity={0.35} color={C.steel} />
      {children}
      {shadow && (
        <ContactShadows
          position={[0, 0.001, 0]}
          scale={Math.max(w, d) * 1.6}
          blur={2.4}
          far={4}
          opacity={0.32}
          color={C.ink}
          frames={1}
        />
      )}
    </>
  );
}
