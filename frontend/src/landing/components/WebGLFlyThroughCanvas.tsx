import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import gsap from 'gsap';
import { useLenis } from 'lenis/react';

/**
 * Full-viewport Three.js 3D Fly-Through Corridor synced 1:1 to Lenis scroll progress & velocity.
 * Crisp Canvas (#F4F6FA), Deep Royal Navy (#0B1B36), Soft Navy (#1C396B), Champagne Gold (#C8A45D).
 */
export function WebGLFlyThroughCanvas() {
  const containerRef = useRef<HTMLDivElement>(null);
  const scrollState = useRef({ progress: 0, velocity: 0, mouseX: 0, mouseY: 0 });

  useLenis(({ progress, velocity }) => {
    scrollState.current.progress = progress;
    scrollState.current.velocity = velocity;
  });

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf4f6fa);
    scene.fog = new THREE.FogExp2(0xf4f6fa, 0.014);

    const camera = new THREE.PerspectiveCamera(
      52,
      window.innerWidth / window.innerHeight,
      0.1,
      220,
    );
    camera.position.set(0, 0, 10);

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    // 18 architectural 3D ledger gate frames along the -Z corridor
    const gateGroup = new THREE.Group();
    const palette = [0x0b1b36, 0x1c396b, 0xc8a45d, 0x0b1b36];
    const frames: THREE.LineSegments[] = [];

    for (let i = 0; i < 18; i++) {
      const z = -i * 9.5;
      const w = 13 + (i % 2) * 1.6;
      const h = 7.8 + (i % 2) * 0.9;
      const boxGeo = new THREE.BoxGeometry(w, h, 0.08);
      const edges = new THREE.EdgesGeometry(boxGeo);
      const color = palette[Math.floor((i / 18) * palette.length) % palette.length];
      const mat = new THREE.LineBasicMaterial({
        color,
        transparent: true,
        opacity: 0.36,
      });
      const line = new THREE.LineSegments(edges, mat);
      line.position.set(0, 0, z);
      line.rotation.z = (i % 2 === 0 ? 1 : -1) * 0.035 * i;
      gateGroup.add(line);
      frames.push(line);
      boxGeo.dispose();
    }
    scene.add(gateGroup);

    // Perspective corridor guide rails
    const railGeo = new THREE.BufferGeometry();
    const railPoints: number[] = [];
    const corners = [
      [-7.2, 4.4],
      [7.2, 4.4],
      [7.2, -4.4],
      [-7.2, -4.4],
    ];
    for (const [cx, cy] of corners) {
      railPoints.push(cx, cy, 12, cx, cy, -180);
    }
    railGeo.setAttribute('position', new THREE.Float32BufferAttribute(railPoints, 3));
    const railMat = new THREE.LineBasicMaterial({
      color: 0x94a3b8,
      transparent: true,
      opacity: 0.7,
    });
    const rails = new THREE.LineSegments(railGeo, railMat);
    scene.add(rails);

    // 260 crisp architectural data nodes
    const particleCount = 260;
    const pPositions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      pPositions[i * 3] = (Math.random() - 0.5) * 24;
      pPositions[i * 3 + 1] = (Math.random() - 0.5) * 14;
      pPositions[i * 3 + 2] = 10 - Math.random() * 185;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pPositions, 3));
    const pMat = new THREE.PointsMaterial({
      color: 0xc8a45d,
      size: 0.085,
      transparent: true,
      opacity: 0.45,
    });
    const particles = new THREE.Points(pGeo, pMat);
    scene.add(particles);

    const onMouseMove = (e: MouseEvent) => {
      scrollState.current.mouseX = (e.clientX / window.innerWidth - 0.5) * 2;
      scrollState.current.mouseY = (e.clientY / window.innerHeight - 0.5) * 2;
    };
    if (!reduce) {
      window.addEventListener('mousemove', onMouseMove, { passive: true });
    }

    const onResize = () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    };
    window.addEventListener('resize', onResize);

    let currentZ = 10;
    let currentX = 0;
    let currentY = 0;
    let currentFov = 52;

    const renderFrame = () => {
      if (!reduce) {
        const targetZ = 10 - scrollState.current.progress * 150;
        const targetX = scrollState.current.mouseX * 0.75;
        const targetY = -scrollState.current.mouseY * 0.45;
        const speedBoost = Math.min(7, Math.abs(scrollState.current.velocity) * 0.14);
        const targetFov = 52 + speedBoost;

        currentZ += (targetZ - currentZ) * 0.1;
        currentX += (targetX - currentX) * 0.08;
        currentY += (targetY - currentY) * 0.08;
        currentFov += (targetFov - currentFov) * 0.1;

        camera.position.set(currentX, currentY, currentZ);
        camera.lookAt(currentX * 0.25, currentY * 0.25, currentZ - 24);
        if (Math.abs(camera.fov - currentFov) > 0.02) {
          camera.fov = currentFov;
          camera.updateProjectionMatrix();
        }

        for (let i = 0; i < frames.length; i++) {
          frames[i].rotation.z += 0.0004 * (i % 2 === 0 ? 1 : -1);
        }
      }
      renderer.render(scene, camera);
    };

    if (reduce) {
      renderer.render(scene, camera);
    } else {
      gsap.ticker.add(renderFrame);
    }

    return () => {
      gsap.ticker.remove(renderFrame);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('resize', onResize);
      railGeo.dispose();
      railMat.dispose();
      pGeo.dispose();
      pMat.dispose();
      for (const f of frames) {
        f.geometry.dispose();
        (f.material as THREE.Material).dispose();
      }
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0"
    />
  );
}
