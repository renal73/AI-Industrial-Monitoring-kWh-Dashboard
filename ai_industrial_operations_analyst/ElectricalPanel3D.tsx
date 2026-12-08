'use client';

import { Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { ContactShadows, OrbitControls } from '@react-three/drei';

export type PanelStatus = 'normal' | 'warning' | 'critical' | 'stale' | 'offline';

export type ElectricalPanel3DProps = {
  deviceId: number;
  displayName: string;
  areaGroup: string;
  status: PanelStatus;
  lastUpdatedLabel: string;
  dimensions?: { width: number; height: number; depth: number };
  className?: string;
};

const STATUS_COLOR: Record<PanelStatus, string> = {
  normal: '#22c55e',
  warning: '#f59e0b',
  critical: '#ef4444',
  stale: '#a3a3a3',
  offline: '#64748b',
};

type CabinetProps = {
  width: number;
  height: number;
  depth: number;
  status: PanelStatus;
};

function Cabinet({ width, height, depth, status }: CabinetProps) {
  const frontZ = depth / 2;
  const bodyCenterY = height / 2 + 0.12;
  const doorColor = '#cbd5e1';
  const statusColor = STATUS_COLOR[status];
  const vents = Array.from({ length: 6 }, (_, index) => index);

  return (
    <group position={[0, 0, 0]}>
      {/* Plinth and enclosure shell */}
      <mesh position={[0, 0.09, 0]} castShadow receiveShadow>
        <boxGeometry args={[width * 0.94, 0.18, depth * 0.92]} />
        <meshStandardMaterial color="#334155" metalness={0.55} roughness={0.48} />
      </mesh>
      <mesh position={[0, bodyCenterY, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, height, depth]} />
        <meshStandardMaterial color="#94a3b8" metalness={0.48} roughness={0.42} />
      </mesh>

      {/* Front door: a slightly proud face creates an isometric cabinet silhouette */}
      <mesh position={[0, bodyCenterY, frontZ + 0.022]} castShadow>
        <boxGeometry args={[width * 0.91, height * 0.94, 0.045]} />
        <meshStandardMaterial color={doorColor} metalness={0.34} roughness={0.38} />
      </mesh>

      {/* Top nameplate */}
      <mesh position={[0, height * 0.91 + 0.12, frontZ + 0.052]}>
        <boxGeometry args={[width * 0.52, 0.13, 0.025]} />
        <meshStandardMaterial color="#1e293b" metalness={0.2} roughness={0.6} />
      </mesh>

      {/* Meter display window */}
      <mesh position={[0, height * 0.72 + 0.12, frontZ + 0.056]}>
        <boxGeometry args={[width * 0.38, 0.30, 0.025]} />
        <meshStandardMaterial color="#0f172a" emissive="#0b1d2d" emissiveIntensity={0.35} roughness={0.24} />
      </mesh>
      <mesh position={[0, height * 0.72 + 0.12, frontZ + 0.073]}>
        <boxGeometry args={[width * 0.31, 0.20, 0.008]} />
        <meshStandardMaterial color="#164e63" emissive="#0e7490" emissiveIntensity={0.24} roughness={0.2} />
      </mesh>

      {/* R / S / T indicator lamps — illustrative components, not actual meter states */}
      {([-1, 0, 1] as const).map((offset, index) => (
        <mesh
          key={index}
          position={[offset * width * 0.12, height * 0.53 + 0.12, frontZ + 0.075]}
          castShadow
        >
          <sphereGeometry args={[0.045, 18, 14]} />
          <meshStandardMaterial
            color={['#dc2626', '#eab308', '#16a34a'][index]}
            emissive={['#7f1d1d', '#713f12', '#14532d'][index]}
            emissiveIntensity={0.35}
            roughness={0.22}
          />
        </mesh>
      ))}

      {/* Door handle */}
      <mesh position={[width * 0.34, bodyCenterY, frontZ + 0.085]} castShadow>
        <boxGeometry args={[0.045, height * 0.22, 0.07]} />
        <meshStandardMaterial color="#475569" metalness={0.82} roughness={0.25} />
      </mesh>

      {/* Ventilation slots */}
      {vents.map((index) => (
        <mesh
          key={index}
          position={[0, height * 0.22 + 0.12 + index * 0.055, frontZ + 0.052]}
        >
          <boxGeometry args={[width * 0.30, 0.014, 0.012]} />
          <meshStandardMaterial color="#64748b" metalness={0.2} roughness={0.7} />
        </mesh>
      ))}

      {/* Application status beacon: this is a UI overlay, not a physical electrical indicator */}
      <mesh position={[width * 0.36, height + 0.22, 0]} castShadow>
        <cylinderGeometry args={[0.085, 0.085, 0.10, 20]} />
        <meshStandardMaterial color="#334155" metalness={0.55} roughness={0.35} />
      </mesh>
      <mesh position={[width * 0.36, height + 0.31, 0]} castShadow>
        <sphereGeometry args={[0.075, 20, 16]} />
        <meshStandardMaterial color={statusColor} emissive={statusColor} emissiveIntensity={0.65} />
      </mesh>
    </group>
  );
}

function Scene(props: Required<Pick<ElectricalPanel3DProps, 'status'>> & {
  dimensions: NonNullable<ElectricalPanel3DProps['dimensions']>;
}) {
  return (
    <>
      <color attach="background" args={['#e2e8f0']} />
      <ambientLight intensity={0.85} />
      <directionalLight position={[4, 7, 5]} intensity={2.0} castShadow />
      <directionalLight position={[-4, 3, -3]} intensity={0.55} />
      <Cabinet {...props.dimensions} status={props.status} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.015, 0]} receiveShadow>
        <planeGeometry args={[12, 12]} />
        <meshStandardMaterial color="#e2e8f0" roughness={0.92} />
      </mesh>
      <ContactShadows position={[0, 0.015, 0]} opacity={0.30} scale={5} blur={2.2} far={4} />
      <OrbitControls
        makeDefault
        enablePan={false}
        minDistance={2.8}
        maxDistance={7.5}
        minPolarAngle={0.45}
        maxPolarAngle={1.48}
        target={[0, 1.0, 0]}
      />
    </>
  );
}

export default function ElectricalPanel3D({
  deviceId,
  displayName,
  areaGroup,
  status,
  lastUpdatedLabel,
  dimensions = { width: 1.05, height: 1.85, depth: 0.60 },
  className,
}: ElectricalPanel3DProps) {
  return (
    <section className={className} aria-label={`3D visualization for ${displayName}`}>
      <div className="relative h-[360px] overflow-hidden rounded-xl border border-slate-200 bg-slate-100">
        <Canvas
          shadows
          dpr={[1, 1.6]}
          camera={{ position: [3.4, 2.8, 4.6], fov: 34 }}
          gl={{ antialias: true, alpha: false }}
        >
          <Suspense fallback={null}>
            <Scene status={status} dimensions={dimensions} />
          </Suspense>
        </Canvas>
        <div className="pointer-events-none absolute left-3 top-3 rounded-lg bg-white/90 px-3 py-2 text-xs text-slate-700 shadow-sm">
          <div className="font-semibold">{displayName}</div>
          <div>{areaGroup} · Device ID {deviceId}</div>
        </div>
        <div className="pointer-events-none absolute bottom-3 left-3 rounded-md bg-white/90 px-2.5 py-1.5 text-xs text-slate-700 shadow-sm">
          <span className="mr-2 inline-block h-2 w-2 rounded-full" style={{ backgroundColor: STATUS_COLOR[status] }} />
          {status.toUpperCase()} · {lastUpdatedLabel}
        </div>
      </div>
      <p className="mt-2 text-xs text-slate-500">
        Conceptual isometric cabinet model. Proportions and visible components are illustrative, not a verified physical drawing.
      </p>
    </section>
  );
}
