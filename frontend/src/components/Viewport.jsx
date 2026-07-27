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

// OpenSCAD is Z-up; the mesh is converted to Three.js' Y-up frame via
// rotateX(-90deg), which maps (x, y, z) -> (x, z, -y). Vortex markers arrive
// in the same OpenSCAD frame and need the identical remap (plus, for
// positions only, the mesh's centering offset) to land on the model.
function scadToThree([x, y, z]) {
  return new THREE.Vector3(x, z, -y);
}

/** Small diagonal-stripe "barber pole" texture: animating its UV offset
 *  reads as rotation around the tube's axis without touching geometry. */
let stripeTexture = null;
function getStripeTexture() {
  if (stripeTexture) return stripeTexture;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 32;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, 32, 32);
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 10;
  for (let i = -32; i < 64; i += 16) {
    ctx.beginPath();
    ctx.moveTo(i, 32);
    ctx.lineTo(i + 32, 0);
    ctx.stroke();
  }
  stripeTexture = new THREE.CanvasTexture(canvas);
  stripeTexture.wrapS = stripeTexture.wrapT = THREE.RepeatWrapping;
  stripeTexture.repeat.set(3, 1);
  return stripeTexture;
}

/** One counter-rotating vortex-pair glyph: two short helical tubes bent
 *  around the marker's chord direction, offset either side along the span
 *  direction, spinning in opposite senses (barber-pole texture scroll). */
function buildVortexGlyph(marker) {
  const chordDir = scadToThree(marker.chordDir).normalize();
  const spanDir = scadToThree(marker.spanDir).normalize();
  const normalDir = scadToThree(marker.normalDir).normalize();
  // Float the whole glyph off the blade surface along the true outward
  // normal (from the probed opposite-face point) — building it straight
  // along chordDir alone left it running flush along/inside the solid
  // blade, invisible behind the opaque mesh from almost every angle.
  const origin = scadToThree(marker.position).add(normalDir.clone().multiplyScalar(3.5));

  const group = new THREE.Group();
  const tubes = [];
  const radius = 2;
  const length = 16;
  const turns = 2.2;
  const segments = 24;
  const spanOffset = 4.2;

  [-1, 1].forEach((sign) => {
    const points = [];
    for (let i = 0; i <= segments; i++) {
      const t = i / segments;
      const angle = sign * turns * t * Math.PI * 2;
      const along = chordDir.clone().multiplyScalar(t * length);
      const out = spanDir.clone().multiplyScalar(Math.cos(angle) * radius);
      const up = normalDir.clone().multiplyScalar(Math.sin(angle) * radius);
      points.push(
        origin
          .clone()
          .add(spanDir.clone().multiplyScalar(sign * spanOffset))
          .add(along)
          .add(out)
          .add(up)
      );
    }
    const curve = new THREE.CatmullRomCurve3(points);
    const geometry = new THREE.TubeGeometry(curve, segments, 0.8, 6, false);
    const material = new THREE.MeshBasicMaterial({
      map: getStripeTexture(),
      color: sign > 0 ? 0x4de3ff : 0xff5ec8,
      transparent: true,
      opacity: 0.95,
      depthWrite: false,
      depthTest: false,
    });
    material.map = material.map.clone();
    material.map.needsUpdate = true;
    const mesh = new THREE.Mesh(geometry, material);
    // Schematic overlay, not physical geometry — always draw on top of the
    // opaque blade so it reads clearly regardless of viewing angle.
    mesh.renderOrder = 10;
    group.add(mesh);
    tubes.push({ mesh, sign });
  });

  return { group, tubes };
}

/**
 * Interactive WebGL viewport. Owns the Three.js scene; re-parses and swaps
 * the mesh whenever `stlBuffer` (an ArrayBuffer of binary STL) changes.
 */
export default function Viewport({ stlBuffer, vortexMarkers = [], showVortexOverlay = false }) {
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

    const vortexGroup = new THREE.Group();
    scene.add(vortexGroup);

    // Cap at ~30fps: plenty for orbiting a static model, and it keeps the
    // viewer from starving the CPU-bound OpenSCAD compile on laptops.
    const frameInterval = 1000 / 30;
    let lastFrame = 0;
    renderer.setAnimationLoop((time) => {
      if (time - lastFrame < frameInterval) return;
      const dt = lastFrame ? time - lastFrame : frameInterval;
      lastFrame = time;
      controls.update();
      // Barber-pole scroll on each vortex tube's stripe texture — opposite
      // sign per pair member reads as the two vortices spinning opposite
      // ways, without touching geometry every frame.
      for (const { mesh, sign } of sceneApi.current?.vortexTubes ?? []) {
        mesh.material.map.offset.x += sign * dt * 0.0022;
      }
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

    sceneApi.current = {
      scene, camera, controls, renderer, vortexGroup,
      mesh: null, hasFit: false,
      meshOffset: new THREE.Vector3(),
      vortexTubes: [],
    };

    return () => {
      resizeObserver.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      if (sceneApi.current.mesh) {
        sceneApi.current.mesh.geometry.dispose();
        sceneApi.current.mesh.material.dispose();
      }
      for (const { mesh } of sceneApi.current.vortexTubes) {
        mesh.geometry.dispose();
        mesh.material.map.dispose();
        mesh.material.dispose();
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
    // Center on the axis, base resting on the grid plane. Saved on the API
    // so vortex markers (computed in the same post-rotation frame) can be
    // translated to match.
    const offset = new THREE.Vector3(
      -(box.min.x + box.max.x) / 2,
      -box.min.y,
      -(box.min.z + box.max.z) / 2
    );
    geometry.translate(offset.x, offset.y, offset.z);
    geometry.computeBoundingBox();
    api.meshOffset = offset;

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

  // Rebuild the vortex-pair overlay whenever markers or the toggle change.
  useEffect(() => {
    const api = sceneApi.current;
    if (!api) return;

    for (const { mesh } of api.vortexTubes) {
      api.vortexGroup.remove(mesh);
      mesh.geometry.dispose();
      mesh.material.map.dispose();
      mesh.material.dispose();
    }
    api.vortexTubes = [];

    if (!showVortexOverlay || vortexMarkers.length === 0) return;

    for (const marker of vortexMarkers) {
      const { group, tubes } = buildVortexGlyph(marker);
      group.position.copy(api.meshOffset);
      api.vortexGroup.add(group);
      api.vortexTubes.push(...tubes);
    }
  }, [vortexMarkers, showVortexOverlay]);

  return <div ref={containerRef} className="absolute inset-0" />;
}
