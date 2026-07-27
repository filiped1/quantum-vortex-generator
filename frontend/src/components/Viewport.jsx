import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { STLLoader } from "three/addons/loaders/STLLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import * as BufferGeometryUtils from "three/addons/utils/BufferGeometryUtils.js";

/** Glossy blue PETG-style material. */
function createPetgMaterial() {
  return new THREE.MeshPhysicalMaterial({
    color: 0x1f6fd8,
    metalness: 0.4,
    roughness: 0.22,
    clearcoat: 1.0,
    clearcoatRoughness: 0.12,
    envMapIntensity: 1.15,
  });
}

/**
 * Interactive WebGL viewport. Owns the Three.js scene; re-parses and swaps
 * the mesh whenever `stlBuffer` (an ArrayBuffer of binary STL) changes.
 */
export default function Viewport({ stlBuffer }) {
  const containerRef = useRef(null);
  const sceneApi = useRef(null);

  // One-time scene setup (with full teardown for StrictMode remounts).
  useEffect(() => {
    const container = containerRef.current;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

    const camera = new THREE.PerspectiveCamera(
      42,
      container.clientWidth / container.clientHeight,
      0.1,
      5000
    );
    camera.position.set(180, 140, 180);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.autoRotate = true;
    controls.autoRotateSpeed = 0.8;
    controls.target.set(0, 55, 0);
    // First manual interaction hands over camera authority.
    controls.addEventListener("start", () => {
      controls.autoRotate = false;
    });

    const keyLight = new THREE.DirectionalLight(0xdce9ff, 1.6);
    keyLight.position.set(120, 220, 140);
    const rimLight = new THREE.DirectionalLight(0x45b8ff, 1.1);
    rimLight.position.set(-160, 60, -120);
    const fillLight = new THREE.AmbientLight(0x30405a, 0.9);
    scene.add(keyLight, rimLight, fillLight);

    const grid = new THREE.PolarGridHelper(140, 12, 8, 64, 0x2a4a6e, 0x16283f);
    grid.material.transparent = true;
    grid.material.opacity = 0.5;
    scene.add(grid);

    // Cap at ~30fps: plenty for orbiting a static model, and it keeps the
    // viewer from starving the CPU-bound OpenSCAD compile on laptops.
    const frameInterval = 1000 / 30;
    let lastFrame = 0;
    renderer.setAnimationLoop((time) => {
      if (time - lastFrame < frameInterval) return;
      lastFrame = time;
      controls.update();
      renderer.render(scene, camera);
    });

    const resizeObserver = new ResizeObserver(() => {
      const { clientWidth: w, clientHeight: h } = container;
      if (w === 0 || h === 0) return;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    resizeObserver.observe(container);

    sceneApi.current = { scene, camera, controls, renderer, mesh: null, hasFit: false };

    return () => {
      resizeObserver.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      if (sceneApi.current.mesh) {
        sceneApi.current.mesh.geometry.dispose();
        sceneApi.current.mesh.material.dispose();
      }
      grid.geometry.dispose();
      grid.material.dispose();
      pmrem.dispose();
      renderer.dispose();
      container.removeChild(renderer.domElement);
      sceneApi.current = null;
    };
  }, []);

  // Swap in a new mesh whenever a fresh STL arrives.
  useEffect(() => {
    const api = sceneApi.current;
    if (!api || !stlBuffer) return;

    let geometry = new STLLoader().parse(stlBuffer);
    // STL stores duplicated vertices per facet; welding them lets vertex
    // normals produce a smooth, molded-plastic surface.
    geometry = BufferGeometryUtils.mergeVertices(geometry, 1e-4);
    geometry.computeVertexNormals();
    geometry.rotateX(-Math.PI / 2); // OpenSCAD is Z-up, Three.js is Y-up.
    geometry.computeBoundingBox();
    const box = geometry.boundingBox;
    // Center on the axis, base resting on the grid plane.
    geometry.translate(
      -(box.min.x + box.max.x) / 2,
      -box.min.y,
      -(box.min.z + box.max.z) / 2
    );
    geometry.computeBoundingBox();

    const mesh = new THREE.Mesh(geometry, createPetgMaterial());
    if (api.mesh) {
      api.scene.remove(api.mesh);
      api.mesh.geometry.dispose();
      api.mesh.material.dispose();
    }
    api.scene.add(mesh);
    api.mesh = mesh;

    // Frame the model on first load only, so regeneration doesn't yank
    // the camera away from the user.
    if (!api.hasFit) {
      const size = new THREE.Vector3();
      geometry.boundingBox.getSize(size);
      const radius = Math.max(size.x, size.y, size.z);
      api.controls.target.set(0, size.y * 0.45, 0);
      api.camera.position.set(radius * 1.7, radius * 1.15, radius * 1.7);
      api.hasFit = true;
    }
  }, [stlBuffer]);

  return <div ref={containerRef} className="absolute inset-0" />;
}
