/**
 * Real-Time 18-Bone THREE.SkinnedMesh Procedural Quadruped Rig & Biomechanical Motion Library
 * Target: Three.js r169 (assets/three/three.module.js)
 * Coordinate space: +Z forward, +Y up, feet at y = 0 (matches engine_3d_animal.py normalizeModelToLength)
 */
import * as THREE from './three.module.js';

export const BONE_NAMES = Object.freeze([
  'root',      // 0
  'pelvis',    // 1
  'spineMid',  // 2
  'chest',     // 3
  'neck',      // 4
  'head',      // 5
  'jaw',       // 6
  'tail1',     // 7
  'tail2',     // 8
  'tail3',     // 9
  'FL_upper',  // 10
  'FL_lower',  // 11
  'FR_upper',  // 12
  'FR_lower',  // 13
  'BL_upper',  // 14
  'BL_lower',  // 15
  'BR_upper',  // 16
  'BR_lower',  // 17
]);

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const lerp = (a, b, k) => a + (b - a) * k;
const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0 || 1e-6), 0, 1);
  return t * t * (3 - 2 * t);
};

function percentile(sortedArr, q) {
  if (!sortedArr.length) return 0;
  const idx = clamp(q, 0, 1) * (sortedArr.length - 1);
  const lo = Math.floor(idx);
  const hi = Math.min(sortedArr.length - 1, lo + 1);
  return lerp(sortedArr[lo], sortedArr[hi], idx - lo);
}

function distToSegment(px, py, pz, ax, ay, az, bx, by, bz) {
  const abx = bx - ax, aby = by - ay, abz = bz - az;
  const apx = px - ax, apy = py - ay, apz = pz - az;
  const abLenSq = abx * abx + aby * aby + abz * abz;
  const t = abLenSq > 1e-10 ? clamp((apx * abx + apy * aby + apz * abz) / abLenSq, 0, 1) : 0;
  const cx = ax + abx * t - px;
  const cy = ay + aby * t - py;
  const cz = az + abz * t - pz;
  return Math.hypot(cx, cy, cz);
}

function centroidOf(pts, fallback) {
  if (!pts || !pts.length) return fallback.clone();
  let sx = 0, sy = 0, sz = 0;
  for (let i = 0; i < pts.length; i++) {
    sx += pts[i].x;
    sy += pts[i].y;
    sz += pts[i].z;
  }
  const inv = 1 / pts.length;
  return new THREE.Vector3(sx * inv, sy * inv, sz * inv);
}

/**
 * Extract all vertex positions in rootObject's local coordinate space.
 */
function collectLocalVertices(rootObject) {
  rootObject.updateMatrixWorld(true);
  const rootInv = rootObject.matrixWorld.clone().invert();
  const relMat = new THREE.Matrix4();
  const v = new THREE.Vector3();
  const meshes = [];
  const allPts = [];

  rootObject.traverse((obj) => {
    if (obj.isMesh && obj.geometry?.attributes?.position) {
      meshes.push(obj);
      relMat.multiplyMatrices(rootInv, obj.matrixWorld);
      const pos = obj.geometry.attributes.position;
      for (let i = 0; i < pos.count; i++) {
        v.fromBufferAttribute(pos, i).applyMatrix4(relMat);
        allPts.push({ x: v.x, y: v.y, z: v.z });
      }
    }
  });
  return { meshes, allPts, rootInv };
}

/**
 * Automatically estimate the 18 anatomical joints & capsule segments from vertex distributions.
 */
function estimateAnatomy(allPts) {
  const box = new THREE.Box3();
  for (let i = 0; i < allPts.length; i++) {
    const p = allPts[i];
    if (p.x < box.min.x) box.min.x = p.x;
    if (p.y < box.min.y) box.min.y = p.y;
    if (p.z < box.min.z) box.min.z = p.z;
    if (p.x > box.max.x) box.max.x = p.x;
    if (p.y > box.max.y) box.max.y = p.y;
    if (p.z > box.max.z) box.max.z = p.z;
  }
  const size = box.getSize(new THREE.Vector3());
  const W = Math.max(0.05, size.x);
  const H = Math.max(0.05, size.y);
  const L = Math.max(0.05, size.z);
  const centerZ = (box.min.z + box.max.z) * 0.5;

  // Compute true torso midline X (immune to curved tails like cheetah.glb!)
  const midTorsoPts = allPts.filter(
    (p) => Math.abs(p.z - centerZ) < L * 0.28 && p.y > box.min.y + H * 0.28
  );
  let midX = (box.min.x + box.max.x) * 0.5;
  if (midTorsoPts.length >= 16) {
    const xs = midTorsoPts.map((p) => p.x).sort((a, b) => a - b);
    midX = percentile(xs, 0.5);
  }

  // Detect 4-leg foot clusters (widen Y threshold if needed)
  let footFL = [], footFR = [], footBL = [], footBR = [];
  for (const frac of [0.15, 0.20, 0.26, 0.34]) {
    const yMax = box.min.y + H * frac;
    const low = allPts.filter((p) => p.y <= yMax);
    footFL = low.filter((p) => p.x > midX && p.z > centerZ);
    footFR = low.filter((p) => p.x <= midX && p.z > centerZ);
    footBL = low.filter((p) => p.x > midX && p.z <= centerZ);
    footBR = low.filter((p) => p.x <= midX && p.z <= centerZ);
    if (footFL.length >= 8 && footFR.length >= 8 && footBL.length >= 8 && footBR.length >= 8) break;
  }

  const FL = centroidOf(footFL, new THREE.Vector3(midX + W * 0.22, box.min.y + H * 0.05, centerZ + L * 0.26));
  const FR = centroidOf(footFR, new THREE.Vector3(midX - W * 0.22, box.min.y + H * 0.05, centerZ + L * 0.26));
  const BL = centroidOf(footBL, new THREE.Vector3(midX + W * 0.22, box.min.y + H * 0.05, centerZ - L * 0.26));
  const BR = centroidOf(footBR, new THREE.Vector3(midX - W * 0.22, box.min.y + H * 0.05, centerZ - L * 0.26));

  const frontZ = 0.5 * (FL.z + FR.z);
  const backZ = 0.5 * (BL.z + BR.z);
  const legSpanZ = Math.max(0.15 * L, frontZ - backZ);
  const midLegZ = 0.5 * (frontZ + backZ);

  // Measure true bellyY & backY in the leg-free mid-barrel Z gap
  const barrelZ0 = backZ + legSpanZ * 0.18;
  const barrelZ1 = frontZ - legSpanZ * 0.18;
  let barrelPts = allPts.filter((p) => p.z >= barrelZ0 && p.z <= barrelZ1 && p.y > box.min.y + H * 0.20);
  if (barrelPts.length < 20) {
    barrelPts = allPts.filter((p) => Math.abs(p.z - midLegZ) < L * 0.20 && p.y > box.min.y + H * 0.25);
  }
  const barrelYs = barrelPts.map((p) => p.y).sort((a, b) => a - b);
  const bellyY = barrelYs.length ? percentile(barrelYs, 0.05) : box.min.y + H * 0.36;
  const backY = barrelYs.length ? percentile(barrelYs, 0.95) : box.min.y + H * 0.72;
  const torsoH = Math.max(0.12 * H, backY - bellyY);

  const shoulderY = bellyY + torsoH * 0.38;
  const hipY = bellyY + torsoH * 0.44;
  const pelvisY = bellyY + torsoH * 0.56;
  const chestY = bellyY + torsoH * 0.52;
  const spineMidY = 0.5 * (pelvisY + chestY) + torsoH * 0.04;
  const elbowY = shoulderY * 0.52;
  const kneeY = hipY * 0.52;

  // Spine & Neck & Head & Jaw
  const pelvisPos = new THREE.Vector3(midX, pelvisY, backZ);
  const chestPos = new THREE.Vector3(midX, chestY, frontZ);
  const spineMidPos = new THREE.Vector3(midX, spineMidY, midLegZ);

  let headCandidates = allPts.filter(
    (p) => p.z > frontZ + L * 0.15 && p.y > shoulderY + torsoH * 0.16
  );
  if (headCandidates.length < 18) {
    headCandidates = allPts.filter((p) => p.z > frontZ + L * 0.10 && p.y > bellyY);
  }
  let headPos;
  if (headCandidates.length >= 10) {
    const hSorted = [...headCandidates].sort((a, b) => b.y - a.y);
    const topSlice = hSorted.slice(0, Math.max(8, Math.floor(hSorted.length * 0.65)));
    headPos = centroidOf(topSlice, new THREE.Vector3(midX, backY + torsoH * 0.18, frontZ + L * 0.25));
  } else {
    headPos = new THREE.Vector3(midX, backY + torsoH * 0.18, frontZ + L * 0.25);
  }

  const headMaxZ = headCandidates.length
    ? Math.max(...headCandidates.map((p) => p.z))
    : Math.min(box.max.z, headPos.z + L * 0.14);

  const neckPos = new THREE.Vector3(
    lerp(midX, headPos.x, 0.42),
    lerp(chestY, headPos.y, 0.36),
    lerp(frontZ, headPos.z, 0.42)
  );

  // Jaw pivot sits under cranial base & slightly forward
  const jawPos = new THREE.Vector3(
    headPos.x,
    headPos.y - Math.max(H * 0.055, torsoH * 0.16),
    headPos.z + L * 0.015
  );
  const jawTip = new THREE.Vector3(
    headPos.x,
    jawPos.y - H * 0.03,
    Math.min(box.max.z, lerp(jawPos.z, headMaxZ, 0.88))
  );
  const headTip = new THREE.Vector3(headPos.x, headPos.y, Math.min(box.max.z, headMaxZ));

  // Tail 3-segment spline ordered by geodesic/radial distance from tailStart -> furthest tail tip
  const tailStart = new THREE.Vector3(midX, pelvisY + torsoH * 0.16, backZ - L * 0.11);
  const pureTailPts = allPts.filter(
    (p) => (p.z < backZ - L * 0.13 || (p.x < BR.x - W * 0.08 && p.z < backZ - L * 0.04))
      && p.y > box.min.y + H * 0.11
  );

  let tail1Pos, tail2Pos, tail3Pos, tailTipPos;
  if (pureTailPts.length >= 12) {
    // Sort by Euclidean distance from tailStart so curved/J-hooked tails trace cleanly out to the true tip
    const withDist = pureTailPts
      .map((p) => {
        const dx = p.x - tailStart.x, dy = p.y - tailStart.y, dz = p.z - tailStart.z;
        return { p, d: Math.hypot(dx, dy, dz) };
      })
      .sort((a, b) => a.d - b.d);

    const maxD = withDist[withDist.length - 1].d || 1e-4;
    const band = (loFrac, hiFrac, fallback) => {
      const lo = loFrac * maxD, hi = hiFrac * maxD;
      const sub = withDist.filter((it) => it.d >= lo && it.d <= hi).map((it) => it.p);
      return sub.length ? centroidOf(sub, fallback) : fallback;
    };

    tail1Pos = tailStart.clone().lerp(band(0.05, 0.30, tailStart), 0.55);
    tail2Pos = band(0.32, 0.62, new THREE.Vector3(midX, pelvisY - H * 0.12, backZ - L * 0.24));
    tail3Pos = band(0.64, 0.88, new THREE.Vector3(midX, pelvisY - H * 0.20, backZ - L * 0.34));
    tailTipPos = band(0.90, 1.00, tail3Pos.clone().add(new THREE.Vector3(0, -H * 0.02, -L * 0.06)));
  } else {
    tail1Pos = new THREE.Vector3(midX, pelvisY - H * 0.02, backZ - L * 0.08);
    tail2Pos = new THREE.Vector3(midX, pelvisY - H * 0.08, backZ - L * 0.16);
    tail3Pos = new THREE.Vector3(midX, pelvisY - H * 0.15, backZ - L * 0.24);
    tailTipPos = new THREE.Vector3(midX, pelvisY - H * 0.20, backZ - L * 0.30);
  }

  // 4-leg upper & lower joints
  const flUpperPos = new THREE.Vector3(lerp(midX, FL.x, 0.72), shoulderY, frontZ + L * 0.015);
  const frUpperPos = new THREE.Vector3(lerp(midX, FR.x, 0.72), shoulderY, frontZ + L * 0.015);
  const blUpperPos = new THREE.Vector3(lerp(midX, BL.x, 0.72), hipY, backZ - L * 0.015);
  const brUpperPos = new THREE.Vector3(lerp(midX, BR.x, 0.72), hipY, backZ - L * 0.015);

  const flLowerPos = new THREE.Vector3(FL.x, elbowY, lerp(flUpperPos.z, FL.z, 0.5) - L * 0.018);
  const frLowerPos = new THREE.Vector3(FR.x, elbowY, lerp(frUpperPos.z, FR.z, 0.5) - L * 0.018);
  const blLowerPos = new THREE.Vector3(BL.x, kneeY, lerp(blUpperPos.z, BL.z, 0.5) + L * 0.025);
  const brLowerPos = new THREE.Vector3(BR.x, kneeY, lerp(brUpperPos.z, BR.z, 0.5) + L * 0.025);

  const flFoot = new THREE.Vector3(FL.x, box.min.y, FL.z);
  const frFoot = new THREE.Vector3(FR.x, box.min.y, FR.z);
  const blFoot = new THREE.Vector3(BL.x, box.min.y, BL.z);
  const brFoot = new THREE.Vector3(BR.x, box.min.y, BR.z);

  const jointWorld = {
    root: new THREE.Vector3(midX, box.min.y, 0),
    pelvis: pelvisPos,
    spineMid: spineMidPos,
    chest: chestPos,
    neck: neckPos,
    head: headPos,
    jaw: jawPos,
    tail1: tail1Pos,
    tail2: tail2Pos,
    tail3: tail3Pos,
    FL_upper: flUpperPos,
    FL_lower: flLowerPos,
    FR_upper: frUpperPos,
    FR_lower: frLowerPos,
    BL_upper: blUpperPos,
    BL_lower: blLowerPos,
    BR_upper: brUpperPos,
    BR_lower: brLowerPos,
  };

  // Capsule segments for smooth skin weight calculation (indexed by bone 1..17)
  const capsules = [
    null, // 0: root
    { a: new THREE.Vector3(midX, pelvisY, backZ - L * 0.06), b: spineMidPos, r: Math.max(torsoH * 0.52, L * 0.16) }, // 1: pelvis
    { a: pelvisPos, b: chestPos, r: Math.max(torsoH * 0.54, L * 0.18) }, // 2: spineMid
    { a: spineMidPos, b: neckPos, r: Math.max(torsoH * 0.56, L * 0.18) }, // 3: chest
    { a: neckPos, b: headPos, r: Math.max(torsoH * 0.36, L * 0.12) }, // 4: neck
    { a: headPos, b: headTip, r: Math.max(torsoH * 0.34, L * 0.12) }, // 5: head
    { a: jawPos, b: jawTip, r: Math.max(torsoH * 0.18, L * 0.065) }, // 6: jaw
    { a: tail1Pos, b: tail2Pos, r: L * 0.045 }, // 7: tail1
    { a: tail2Pos, b: tail3Pos, r: L * 0.040 }, // 8: tail2
    { a: tail3Pos, b: tailTipPos, r: L * 0.042 }, // 9: tail3
    { a: flUpperPos, b: flLowerPos, r: L * 0.11 }, // 10: FL_upper
    { a: flLowerPos, b: flFoot, r: L * 0.085 }, // 11: FL_lower
    { a: frUpperPos, b: frLowerPos, r: L * 0.11 }, // 12: FR_upper
    { a: frLowerPos, b: frFoot, r: L * 0.085 }, // 13: FR_lower
    { a: blUpperPos, b: blLowerPos, r: L * 0.115 }, // 14: BL_upper
    { a: blLowerPos, b: blFoot, r: L * 0.085 }, // 15: BL_lower
    { a: brUpperPos, b: brLowerPos, r: L * 0.115 }, // 16: BR_upper
    { a: brLowerPos, b: brFoot, r: L * 0.085 }, // 17: BR_lower
  ];

  return {
    box,
    size,
    W,
    H,
    L,
    midX,
    centerZ,
    frontZ,
    backZ,
    midLegZ,
    bellyY,
    backY,
    torsoH,
    shoulderY,
    hipY,
    feet: { FL, FR, BL, BR },
    jointWorld,
    capsules,
  };
}

/**
 * Compute smooth normalized 4-influence skinIndex & skinWeight for a mesh in rootObject space.
 */
function computeMeshSkinAttributes(geometry, relMat, dims) {
  const posAttr = geometry.attributes.position;
  const count = posAttr.count;
  const skinIndices = new Uint16Array(count * 4);
  const skinWeights = new Float32Array(count * 4);

  const { midX, W, H, L, frontZ, backZ, midLegZ, bellyY, torsoH, feet, jointWorld, capsules } = dims;
  const headY = jointWorld.head.y;
  const jawZ = jointWorld.jaw.z;
  const brFootX = feet.BR.x;
  const sigma = 0.56;
  const invTwoSigmaSq = 1.0 / (2.0 * sigma * sigma);
  const v = new THREE.Vector3();

  // Scratch arrays for top-4 selection without per-vertex allocations
  const topIdx = [0, 0, 0, 0];
  const topW = [0, 0, 0, 0];

  for (let i = 0; i < count; i++) {
    v.fromBufferAttribute(posAttr, i).applyMatrix4(relMat);
    const vx = v.x, vy = v.y, vz = v.z;

    topIdx[0] = topIdx[1] = topIdx[2] = topIdx[3] = 1;
    topW[0] = topW[1] = topW[2] = topW[3] = 0;

    let bestBone = 1;
    let minNormDist = 1e9;

    // Smooth tail vs hind-leg weighting so curved/hooked tails bend cleanly with ZERO binary cliff web
    let rawTailDist = 1e9;
    for (let tb = 7; tb <= 9; tb++) {
      const tc = capsules[tb];
      const td = distToSegment(vx, vy, vz, tc.a.x, tc.a.y, tc.a.z, tc.b.x, tc.b.y, tc.b.z);
      if (td < rawTailDist) rawTailDist = td;
    }
    const tailZFrac = smoothstep(backZ - L * 0.08, backZ - L * 0.19, vz);
    const tailSideFrac = smoothstep(brFootX - W * 0.04, brFootX - W * 0.14, vx) * smoothstep(backZ + L * 0.02, backZ - L * 0.08, vz);
    const tailProx = 1.0 - smoothstep(L * 0.07, L * 0.17, rawTailDist);
    const tailYMask = smoothstep(dims.box.min.y + H * 0.03, dims.box.min.y + H * 0.09, vy);
    const tailBlend = clamp(Math.max(tailZFrac, tailSideFrac * tailProx) * tailYMask, 0, 1);
    const hindLegBlend = clamp((1.0 - tailBlend) * smoothstep(backZ - L * 0.16, backZ - L * 0.06, vz) * (1.0 - smoothstep(bellyY, bellyY + torsoH * 0.22, vy)), 0, 1);

    // Anatomical soft-guard penalties (prevents cross-leg / trunk-leg / skull-jaw / tail-leg artifacts)
    const crossRight = vx < midX ? clamp((midX - vx) / (0.055 * W), 0, 1) * 4.5 : 0;
    const crossLeft = vx > midX ? clamp((vx - midX) / (0.055 * W), 0, 1) * 4.5 : 0;
    const frontGuard = vz < midLegZ ? clamp((midLegZ - vz) / (0.12 * L), 0, 1) * 3.5 : 0;
    const backGuard = vz > midLegZ ? clamp((vz - midLegZ) / (0.12 * L), 0, 1) * 3.5 : 0;
    const headZoneLegGuard = vz > frontZ + L * 0.18
      ? clamp((vz - (frontZ + L * 0.18)) / (0.10 * L), 0, 1) * 5.0
      : 0;
    const tailZoneGuard = hindLegBlend * 8.5 + (vz > backZ - L * 0.07
      ? clamp((vz - (backZ - L * 0.07)) / (0.09 * L), 0, 1) * 4.5
      : 0);
    const tailLegIsolate = tailBlend * 9.0;
    const jawDisallowed = (vz < jawZ - L * 0.06 || vy > headY - H * 0.012 || vy < bellyY) ? 6.5 : 0;

    for (let b = 1; b < 18; b++) {
      const cap = capsules[b];
      let d = distToSegment(vx, vy, vz, cap.a.x, cap.a.y, cap.a.z, cap.b.x, cap.b.y, cap.b.z) / cap.r;

      if (b === 10 || b === 11) d += crossRight + frontGuard + headZoneLegGuard + tailLegIsolate;
      else if (b === 12 || b === 13) d += crossLeft + frontGuard + headZoneLegGuard + tailLegIsolate;
      else if (b === 14 || b === 15) d += crossRight + backGuard + tailLegIsolate;
      else if (b === 16 || b === 17) d += crossLeft + backGuard + tailLegIsolate;
      else if (b === 1 || b === 2 || b === 3) d += tailBlend * 4.2;
      else if (b === 6) d += jawDisallowed;
      else if (b === 7 || b === 8 || b === 9) d += tailZoneGuard;

      if (d < minNormDist) {
        minNormDist = d;
        bestBone = b;
      }

      const w = Math.exp(-(d * d) * invTwoSigmaSq);
      // Insert into sorted top-4
      if (w > topW[3]) {
        let pos = 3;
        while (pos > 0 && w > topW[pos - 1]) {
          topW[pos] = topW[pos - 1];
          topIdx[pos] = topIdx[pos - 1];
          pos--;
        }
        topW[pos] = w;
        topIdx[pos] = b;
      }
    }

    const sum = topW[0] + topW[1] + topW[2] + topW[3];
    const base = i * 4;
    if (sum > 1e-10) {
      const invSum = 1.0 / sum;
      skinIndices[base + 0] = topIdx[0];
      skinIndices[base + 1] = topIdx[1];
      skinIndices[base + 2] = topIdx[2];
      skinIndices[base + 3] = topIdx[3];
      skinWeights[base + 0] = topW[0] * invSum;
      skinWeights[base + 1] = topW[1] * invSum;
      skinWeights[base + 2] = topW[2] * invSum;
      skinWeights[base + 3] = topW[3] * invSum;
    } else {
      skinIndices[base + 0] = bestBone;
      skinIndices[base + 1] = 0;
      skinIndices[base + 2] = 0;
      skinIndices[base + 3] = 0;
      skinWeights[base + 0] = 1.0;
      skinWeights[base + 1] = 0.0;
      skinWeights[base + 2] = 0.0;
      skinWeights[base + 3] = 0.0;
    }
  }

  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skinIndices, 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skinWeights, 4));
}

/**
 * Build the 18-bone THREE.Skeleton and convert all Mesh children of rootObject into bound THREE.SkinnedMesh objects.
 *
 * @param {THREE.Object3D} rootObject - Normalized quadruped root (+Z forward, +Y up, feet at y=0)
 * @param {Object} [opts]
 * @returns {Object} rig handle
 */
export function rigQuadruped(rootObject, opts = {}) {
  const { meshes, allPts, rootInv } = collectLocalVertices(rootObject);
  if (!meshes.length || !allPts.length) {
    throw new Error('rigQuadruped: rootObject contains no Mesh geometry');
  }

  const dims = estimateAnatomy(allPts);
  const jw = dims.jointWorld;

  const parentMap = {
    root: null,
    pelvis: 'root',
    spineMid: 'pelvis',
    chest: 'spineMid',
    neck: 'chest',
    head: 'neck',
    jaw: 'head',
    tail1: 'pelvis',
    tail2: 'tail1',
    tail3: 'tail2',
    FL_upper: 'chest',
    FL_lower: 'FL_upper',
    FR_upper: 'chest',
    FR_lower: 'FR_upper',
    BL_upper: 'pelvis',
    BL_lower: 'BL_upper',
    BR_upper: 'pelvis',
    BR_lower: 'BR_upper',
  };

  const boneMap = {};
  const bones = [];
  const restPose = {};

  for (const name of BONE_NAMES) {
    const bone = new THREE.Bone();
    bone.name = name;
    boneMap[name] = bone;
    bones.push(bone);
  }

  for (const name of BONE_NAMES) {
    const bone = boneMap[name];
    const pName = parentMap[name];
    if (pName) {
      const parent = boneMap[pName];
      parent.add(bone);
      bone.position.copy(jw[name]).sub(jw[pName]);
    } else {
      rootObject.add(bone);
      bone.position.copy(jw[name]);
    }
    restPose[name] = {
      pos: bone.position.clone(),
      rot: bone.rotation.clone(),
      scale: bone.scale.clone(),
      worldPos: jw[name].clone(),
    };
  }

  const skeleton = new THREE.Skeleton(bones);
  rootObject.updateMatrixWorld(true);

  const relMat = new THREE.Matrix4();
  const skinnedMeshes = [];

  for (const mesh of meshes) {
    // Clone geometry if shared or reuse safely
    const geo = opts.cloneGeometry !== false ? mesh.geometry.clone() : mesh.geometry;
    relMat.multiplyMatrices(rootInv, mesh.matrixWorld);
    computeMeshSkinAttributes(geo, relMat, dims);

    const sm = new THREE.SkinnedMesh(geo, mesh.material);
    sm.name = mesh.name;
    sm.position.copy(mesh.position);
    sm.quaternion.copy(mesh.quaternion);
    sm.scale.copy(mesh.scale);
    sm.visible = mesh.visible;
    sm.renderOrder = mesh.renderOrder;
    sm.castShadow = opts.castShadow ?? mesh.castShadow ?? true;
    sm.receiveShadow = opts.receiveShadow ?? mesh.receiveShadow ?? true;
    sm.frustumCulled = false;

    const parent = mesh.parent;
    if (parent) {
      const idx = parent.children.indexOf(mesh);
      parent.remove(mesh);
      parent.add(sm);
      if (idx >= 0 && idx < parent.children.length - 1) {
        parent.children.splice(parent.children.length - 1, 1);
        parent.children.splice(idx, 0, sm);
      }
    }
    skinnedMeshes.push(sm);
  }

  rootObject.updateMatrixWorld(true);
  for (const sm of skinnedMeshes) {
    sm.bind(skeleton);
    sm.normalizeSkinWeights();
  }

  const rig = {
    root: rootObject,
    skeleton,
    bones,
    boneMap,
    meshes: skinnedMeshes,
    dims,
    restPose,
    updateBoneTransforms() {
      rootObject.updateMatrixWorld(true);
      skeleton.update();
    },
    getBoneWorldMatrix(boneName, target = new THREE.Matrix4()) {
      return getBoneWorldMatrix(rig, boneName, target);
    },
    attachToBone(boneName, childObject, attachOpts) {
      return attachToBone(rig, boneName, childObject, attachOpts);
    },
  };

  return rig;
}

/**
 * Copy the world matrix of a named bone into target Matrix4.
 */
export function getBoneWorldMatrix(rig, boneName, target = new THREE.Matrix4()) {
  const bone = rig?.boneMap?.[boneName];
  if (!bone) return null;
  rig.root.updateMatrixWorld(true);
  return target.copy(bone.matrixWorld);
}

/**
 * Attach an Object3D (e.g. skeleton, heart, breath mist emitter) to a named rig bone.
 */
export function attachToBone(rig, boneName, childObject, opts = {}) {
  const bone = rig?.boneMap?.[boneName];
  if (!bone || !childObject) return null;
  rig.root.updateMatrixWorld(true);
  if (opts.preserveWorldTransform) {
    bone.attach(childObject);
  } else {
    bone.add(childObject);
    if (opts.position) childObject.position.copy(opts.position);
    if (opts.rotation) childObject.rotation.copy(opts.rotation);
    if (opts.scale) childObject.scale.copy(opts.scale);
  }
  return bone;
}

/**
 * Patch an existing THREE.ShaderMaterial so it deforms with SkinnedMesh bones in Three.js r169.
 * Built-in MeshStandardMaterial / MeshPhysicalMaterial skin automatically when bound to SkinnedMesh.
 */
export function patchSkinnedShader(mat) {
  if (!mat || !mat.isShaderMaterial) return mat;
  if (mat.userData.__skinnedPatched) return mat;

  let vs = mat.vertexShader || '';
  if (!vs.includes('#include <skinning_pars_vertex>')) {
    if (vs.includes('#include <common>')) {
      vs = vs.replace('#include <common>', '#include <common>\n#include <skinning_pars_vertex>');
    } else {
      vs = '#include <skinning_pars_vertex>\n' + vs;
    }
  }

  if (!vs.includes('#include <skinning_vertex>')) {
    vs = vs.replace(/void\s+main\s*\(\s*(?:void)?\s*\)\s*\{/, (m) => `${m}
      vec3 objectNormal = vec3( normal );
      vec3 transformed = vec3( position );
      #include <skinbase_vertex>
      #include <skinnormal_vertex>
      #include <skinning_vertex>
    `);
    vs = vs
      .replace(/(modelMatrix|modelViewMatrix)\s*\*\s*vec4\s*\(\s*position\s*,\s*1\.0\s*\)/g, '$1 * vec4( transformed, 1.0 )')
      .replace(/mat3\s*\(\s*modelMatrix\s*\)\s*\*\s*normal\b/g, 'mat3( modelMatrix ) * objectNormal')
      .replace(/normalMatrix\s*\*\s*normal\b/g, 'normalMatrix * objectNormal');
  }

  mat.vertexShader = vs;
  mat.userData.__skinnedPatched = true;
  mat.needsUpdate = true;
  return mat;
}

/**
 * Create a skinned ShaderMaterial (`preset: 'xray' | 'thermal'`) or custom ShaderMaterial patched for skinning.
 */
export function createSkinnedShaderMaterial(opts = {}) {
  const preset = opts.preset || opts.mode || 'custom';

  if (preset === 'xray' || preset === 'xray_cutaway') {
    const uniforms = Object.assign(
      {
        uTime: { value: 0.0 },
        uScanY: { value: 0.5 },
        uRimColor: { value: new THREE.Color(0x29ecff) },
        uBaseColor: { value: new THREE.Color(0x063868) },
      },
      opts.uniforms || {}
    );
    return new THREE.ShaderMaterial({
      uniforms,
      transparent: true,
      depthWrite: false,
      side: THREE.FrontSide,
      blending: THREE.NormalBlending,
      vertexShader: `
        #include <common>
        #include <skinning_pars_vertex>
        varying vec3 vNormalW;
        varying vec3 vViewDir;
        varying vec3 vLocalPos;
        void main() {
          #include <beginnormal_vertex>
          #include <skinbase_vertex>
          #include <skinnormal_vertex>
          #include <begin_vertex>
          #include <skinning_vertex>
          vLocalPos = transformed;
          vec4 wp = modelMatrix * vec4(transformed, 1.0);
          vNormalW = normalize(mat3(modelMatrix) * objectNormal);
          vViewDir = normalize(cameraPosition - wp.xyz);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform float uScanY;
        uniform vec3 uRimColor;
        uniform vec3 uBaseColor;
        varying vec3 vNormalW;
        varying vec3 vViewDir;
        varying vec3 vLocalPos;
        void main() {
          vec3 N = normalize(vNormalW);
          vec3 V = normalize(vViewDir);
          float ndotv = abs(dot(N, V));
          float fresnel = pow(1.0 - ndotv, 2.35);
          float scan = exp(-pow((vLocalPos.z - sin(uTime * 1.35) * 0.80) * 5.2, 2.0));
          vec3 col = mix(uBaseColor, uRimColor, fresnel) * (0.48 + 0.96 * fresnel + 0.36 * scan);
          float alpha = clamp(0.08 + 0.68 * fresnel + 0.14 * scan, 0.0, 0.80);
          gl_FragColor = vec4(col, alpha);
        }
      `,
    });
  }

  if (preset === 'thermal' || preset === 'thermal_ir') {
    const uniforms = Object.assign(
      {
        uTime: { value: 0.0 },
        uHeatLevel: { value: 0.92 },
      },
      opts.uniforms || {}
    );
    return new THREE.ShaderMaterial({
      uniforms,
      vertexShader: `
        #include <common>
        #include <skinning_pars_vertex>
        varying vec3 vObjPos;
        varying vec3 vNormalW;
        varying vec3 vViewDir;
        varying float vBoneHeat;

        float heatForBone(int idx) {
          if (idx == 3) return 0.98; // chest (heart & lungs)
          if (idx == 5) return 0.92; // head (overheating brain)
          if (idx == 4) return 0.86; // neck
          if (idx == 6) return 0.82; // jaw
          if (idx == 2) return 0.80; // spineMid
          if (idx == 1) return 0.62; // pelvis
          if (idx == 10 || idx == 12 || idx == 14 || idx == 16) return 0.60; // upper limbs
          if (idx == 7) return 0.36; // tail base
          if (idx == 11 || idx == 13 || idx == 15 || idx == 17) return 0.24; // lower limbs
          if (idx == 8) return 0.22; // tail mid
          if (idx == 9) return 0.12; // tail tip
          return 0.50;
        }

        void main() {
          #include <beginnormal_vertex>
          #include <skinbase_vertex>
          #include <skinnormal_vertex>
          #include <begin_vertex>
          #include <skinning_vertex>
          vObjPos = position;
          #ifdef USE_SKINNING
            vBoneHeat = heatForBone(int(skinIndex.x)) * skinWeight.x
                      + heatForBone(int(skinIndex.y)) * skinWeight.y
                      + heatForBone(int(skinIndex.z)) * skinWeight.z
                      + heatForBone(int(skinIndex.w)) * skinWeight.w;
          #else
            vBoneHeat = 0.65;
          #endif
          vec4 wp = modelMatrix * vec4(transformed, 1.0);
          vNormalW = normalize(mat3(modelMatrix) * objectNormal);
          vViewDir = normalize(cameraPosition - wp.xyz);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform float uHeatLevel;
        varying vec3 vObjPos;
        varying vec3 vNormalW;
        varying vec3 vViewDir;
        varying float vBoneHeat;

        vec3 ironbow(float t) {
          t = clamp(t, 0.0, 1.0);
          vec3 c0 = vec3(0.05, 0.01, 0.19);
          vec3 c1 = vec3(0.28, 0.03, 0.52);
          vec3 c2 = vec3(0.78, 0.08, 0.43);
          vec3 c3 = vec3(0.99, 0.37, 0.04);
          vec3 c4 = vec3(1.00, 0.84, 0.12);
          vec3 c5 = vec3(1.00, 0.99, 0.84);
          if (t < 0.22) return mix(c0, c1, t / 0.22);
          if (t < 0.44) return mix(c1, c2, (t - 0.22) / 0.22);
          if (t < 0.68) return mix(c2, c3, (t - 0.44) / 0.24);
          if (t < 0.86) return mix(c3, c4, (t - 0.68) / 0.18);
          return mix(c4, c5, (t - 0.86) / 0.14);
        }

        void main() {
          float mottle = 0.055 * sin(vObjPos.x * 16.0 + vObjPos.z * 11.0 + uTime * 2.2)
                       + 0.035 * cos(vObjPos.y * 19.0 - uTime * 3.0);
          float pulse = 0.045 * sin(uTime * 5.2);
          float heat = (0.08 + vBoneHeat * 0.92 + mottle + pulse) * uHeatLevel;

          vec3 N = normalize(vNormalW);
          vec3 V = normalize(vViewDir);
          float rimCool = pow(1.0 - abs(dot(N, V)), 2.0) * 0.24;
          heat = clamp(heat - rimCool, 0.04, 1.0);

          vec3 col = ironbow(heat);
          col *= mix(0.86, 1.05, smoothstep(0.76, 1.0, heat));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
  }

  const mat = new THREE.ShaderMaterial(opts);
  return patchSkinnedShader(mat);
}

/**
 * Swap materials across all SkinnedMesh children of a rig while preserving skeleton binding.
 * @param {Object} rig
 * @param {THREE.Material | ((mesh: THREE.SkinnedMesh, idx: number) => THREE.Material)} matFactory
 */
export function applyMaterialToRig(rig, matFactory) {
  if (!rig || !rig.meshes) return [];
  const applied = [];
  for (let i = 0; i < rig.meshes.length; i++) {
    const m = rig.meshes[i];
    const nextMat = typeof matFactory === 'function' ? matFactory(m, i) : matFactory;
    if (nextMat) {
      if (nextMat.isShaderMaterial) patchSkinnedShader(nextMat);
      m.material = nextMat;
      applied.push(nextMat);
    }
  }
  return applied;
}

function resetRigToRest(rig) {
  for (const name of BONE_NAMES) {
    const b = rig.boneMap[name];
    const rp = rig.restPose[name];
    b.position.copy(rp.pos);
    b.rotation.copy(rp.rot);
    b.scale.copy(rp.scale);
  }
}

/**
 * Evaluate rotary gallop leg pose at normalized phase u in [0, 1).
 * Note: Three.js +X right-hand rule on downward leg (-Y):
 *   rx < 0 swings leg FORWARD (+Z), rx > 0 swings leg BACKWARD (-Z).
 */
function applyGallopPose(rig, phase, intensity = 1.0, speedNorm = 1.0) {
  const b = rig.boneMap;
  const H = rig.dims.H;
  const tau = Math.PI * 2;
  const ang = phase * tau;

  // Spine arch/uncoil (±26 deg = ±0.46 rad total across pelvis + spineMid + chest)
  const spineWave = Math.sin(ang);
  const archAmt = 0.46 * intensity; // ~26.3 degrees total
  b.pelvis.rotation.x = -spineWave * archAmt * 0.36;
  b.spineMid.rotation.x = spineWave * archAmt * 0.56;
  b.chest.rotation.x = spineWave * archAmt * 0.44;

  // Suspension arc: lift during extended & gathered flight phases
  const flight = Math.pow(Math.abs(Math.sin(ang * 2.0)), 1.2);
  b.root.position.y += H * (0.06 + 0.11 * flight) * intensity;

  // Gyro-stabilized head looking forward (counter-rotates ~84% of spine pitch)
  const totalPitch = b.pelvis.rotation.x + b.spineMid.rotation.x + b.chest.rotation.x;
  b.neck.rotation.x = -totalPitch * 0.60 + 0.14 * intensity;
  b.head.rotation.x = -totalPitch * 0.34 - 0.10 * intensity;

  // Rotary gallop leg phases: FR -> FL -> gathered flight -> BR -> BL -> extended flight
  const legPhases = {
    FR: (phase + 0.00) % 1.0,
    FL: (phase + 0.14) % 1.0,
    BR: (phase + 0.52) % 1.0,
    BL: (phase + 0.66) % 1.0,
  };

  const footContacts = {};
  let pawStrike = false;

  for (const [prefix, lp] of Object.entries(legPhases)) {
    const isFront = prefix[0] === 'F';
    const upper = b[`${prefix}_upper`];
    const lower = b[`${prefix}_lower`];
    const a = lp * tau;

    // Swing forward (-rx) -> strike -> sweep back (+rx)
    const swing = Math.sin(a);
    const ampUpper = (isFront ? 0.84 : 0.90) * intensity;
    upper.rotation.x = -swing * ampUpper + (isFront ? -0.06 : 0.08) * intensity;

    // Lower leg tucks cleanly on forward recovery (cos(a) > 0), extends before strike
    const tuck = Math.max(0, Math.cos(a - 0.35));
    const push = Math.max(0, -Math.sin(a));
    if (isFront) {
      lower.rotation.x = (0.95 * tuck - 0.28 * Math.max(0, swing)) * intensity;
    } else {
      lower.rotation.x = (0.88 * tuck - 0.32 * push) * intensity;
    }

    // Contact window around lp in [0.16..0.38]
    const contact = lp > 0.15 && lp < 0.38;
    footContacts[prefix] = contact;
    if (Math.abs(lp - 0.17) < 0.045 * Math.max(0.6, speedNorm)) {
      pawStrike = true;
    }
  }

  // Whipping rudder tail lifted cleanly behind pelvis (smooth swing with zero seam pull)
  b.tail1.rotation.x = (0.18 - spineWave * 0.22) * intensity;
  b.tail2.rotation.x = (0.14 - Math.sin(ang - 0.55) * 0.24) * intensity;
  b.tail3.rotation.x = (0.10 - Math.sin(ang - 1.1) * 0.26) * intensity;
  b.tail1.rotation.y = Math.sin(ang * 0.5) * 0.14 * intensity;
  b.tail2.rotation.y = Math.sin(ang * 0.5 - 0.6) * 0.22 * intensity;

  return { pawStrike, footContacts };
}

/**
 * Deterministic biomechanical pose solver for all 8 modes.
 *
 * Modes:
 *   1. gallop
 *   2. slip_fall
 *   3. idle_alert
 *   4. spine_flex_slowmo
 *   5. stumble_overheat
 *   6. collapse_pant
 *   7. scramble_flee
 *   8. lion_stalk
 *
 * @param {Object} rig - Result of rigQuadruped()
 * @param {string} mode
 * @param {number} t - Time in seconds (or normalized progress when mode uses opts.duration)
 * @param {Object} [opts]
 * @returns {Object} pose telemetry ({ mode, t, phase, pawStrike, footContacts, jawOpen, ... })
 */
export function updateQuadrupedPose(rig, mode, t = 0, opts = {}) {
  resetRigToRest(rig);
  const b = rig.boneMap;
  const { H, L, bellyY, torsoH } = rig.dims;
  const tau = Math.PI * 2;

  let phase = 0;
  let pawStrike = false;
  let footContacts = { FL: true, FR: true, BL: true, BR: true };
  let jawOpen = 0;

  if (mode === 'gallop') {
    const strideHz = opts.strideHz ?? 3.1;
    phase = ((t * strideHz) % 1.0 + 1.0) % 1.0;
    const res = applyGallopPose(rig, phase, opts.intensity ?? 1.0, strideHz / 3.0);
    pawStrike = res.pawStrike;
    footContacts = res.footContacts;
  } else if (mode === 'slip_fall') {
    const dur = opts.duration ?? 2.4;
    const u = clamp(opts.progress ?? (t / dur), 0, 1);
    const fallT = opts.fallT ?? 0.55;

    if (u < fallT - 0.18) {
      // Fast gallop entering sharp turn
      const gp = ((t * 3.1) % 1.0 + 1.0) % 1.0;
      phase = gp;
      const res = applyGallopPose(rig, gp, 0.95, 1.0);
      pawStrike = res.pawStrike;
      footContacts = res.footContacts;
      const bank = smoothstep(0.10, fallT - 0.18, u);
      b.root.rotation.y = bank * 0.28;
      b.pelvis.rotation.z = bank * 0.22;
    } else if (u < fallT) {
      // Skid: hind legs kick out laterally, forelegs lose grip
      const s = smoothstep(fallT - 0.18, fallT, u);
      phase = s;
      b.root.rotation.y = lerp(0.28, 0.62, s);
      b.root.position.y -= s * bellyY * 0.42;
      b.pelvis.rotation.z = lerp(0.22, 0.85, s);
      b.pelvis.rotation.x = 0.20 * s;
      b.spineMid.rotation.y = -0.35 * s;
      b.chest.rotation.z = 0.30 * s;
      b.BL_upper.rotation.z = -0.68 * s;
      b.BR_upper.rotation.z = -0.52 * s;
      b.BL_upper.rotation.x = 0.45 * s;
      b.BR_upper.rotation.x = 0.20 * s;
      b.FL_upper.rotation.x = -0.75 * s;
      b.FR_upper.rotation.x = -0.50 * s;
      b.FL_lower.rotation.x = 0.55 * s;
      b.FR_lower.rotation.x = 0.70 * s;
      b.neck.rotation.y = -0.40 * s;
      b.head.rotation.z = -0.35 * s;
      b.tail1.rotation.y = 0.65 * s;
      b.tail2.rotation.y = 0.50 * s;
      jawOpen = 0.25 * s;
      b.jaw.rotation.x = jawOpen * 0.35;
      footContacts = { FL: false, FR: false, BL: true, BR: false };
    } else {
      // Collapse onto dirt at fallT with damped elastic impact bounce
      const dt = (u - fallT) / Math.max(0.05, 1 - fallT);
      phase = 1.0;
      const settle = smoothstep(0.0, 0.26, dt);
      const bounce = Math.exp(-dt * 8.5) * Math.abs(Math.sin(dt * Math.PI * 3.5)) * 0.10;
      const dropY = Math.max(bellyY * 0.86, rig.dims.jointWorld.pelvis.y - rig.dims.W * 0.26);
      b.root.position.y -= dropY * lerp(0.55, 1.0, settle) - H * bounce;
      b.root.rotation.y = 0.64;
      b.pelvis.rotation.z = lerp(0.85, 1.32, settle); // rolled onto right side (~75 deg)
      b.spineMid.rotation.z = 0.14 * settle;
      b.spineMid.rotation.x = 0.18 * settle;
      b.chest.rotation.y = -0.22 * settle;
      b.FL_upper.rotation.x = -0.55;
      b.FL_lower.rotation.x = 0.85;
      b.FR_upper.rotation.x = -0.30;
      b.FR_lower.rotation.x = 0.65;
      b.BL_upper.rotation.x = -0.45;
      b.BL_upper.rotation.z = -0.35;
      b.BL_lower.rotation.x = 0.95;
      b.BR_upper.rotation.x = -0.20;
      b.BR_lower.rotation.x = 0.80;
      b.neck.rotation.z = -0.45 * settle;
      b.neck.rotation.x = 0.25 * settle;
      b.head.rotation.z = -0.35 * settle;
      b.tail1.rotation.z = -0.35 * settle;
      b.tail2.rotation.y = 0.45 * Math.exp(-dt * 4.0);
      jawOpen = 0.35 * (1.0 - 0.5 * settle);
      b.jaw.rotation.x = jawOpen * 0.35;
      pawStrike = dt < 0.08;
      footContacts = { FL: false, FR: false, BL: false, BR: false };
    }
  } else if (mode === 'idle_alert') {
    phase = ((t * 0.35) % 1.0 + 1.0) % 1.0;
    const breath = Math.sin(t * 2.4);
    const shift = Math.sin(t * 0.75);
    // Continuous ribcage breathing (never frozen!)
    b.chest.scale.set(1.0 + breath * 0.025, 1.0 + breath * 0.032, 1.0);
    b.spineMid.scale.set(1.0 + breath * 0.018, 1.0 + breath * 0.022, 1.0);
    b.chest.rotation.x = -breath * 0.02;

    // Subtle weight shift across paws
    b.pelvis.position.x += shift * H * 0.012;
    b.root.rotation.z = shift * 0.018;
    b.FL_upper.rotation.x = -0.04 + shift * 0.025;
    b.FR_upper.rotation.x = -0.04 - shift * 0.025;

    // Natural head scan left/right + micro ear/head flicks
    const scan = Math.sin(t * 0.9) * 0.24 + Math.sin(t * 0.37 + 1.2) * 0.14;
    const earTwitch = Math.pow(Math.max(0, Math.sin(t * 7.5) * Math.sin(t * 1.9)), 6) * 0.08;
    b.neck.rotation.y = scan * 0.55;
    b.neck.rotation.x = -0.08 + Math.sin(t * 1.1) * 0.03;
    b.head.rotation.y = scan * 0.65;
    b.head.rotation.z = earTwitch + Math.sin(t * 0.8) * 0.03;
    b.head.rotation.x = 0.05;

    // Smooth S-wave tail
    b.tail1.rotation.y = Math.sin(t * 1.4) * 0.14;
    b.tail2.rotation.y = Math.sin(t * 1.4 - 0.8) * 0.22;
    b.tail3.rotation.y = Math.sin(t * 1.4 - 1.6) * 0.30;
    b.tail1.rotation.x = 0.08 + Math.cos(t * 1.1) * 0.06;
    b.tail2.rotation.x = Math.cos(t * 1.1 - 0.7) * 0.10;
  } else if (mode === 'spine_flex_slowmo') {
    const freq = opts.freq ?? 0.48;
    phase = ((t * freq) % 1.0 + 1.0) % 1.0;
    const ang = phase * tau;
    const flex = Math.sin(ang); // +1 coiled/arched, -1 hyper-extended

    // Exaggerated slow-mo spine spring (+/- 29 deg)
    b.pelvis.rotation.x = -flex * 0.18;
    b.spineMid.rotation.x = flex * 0.32;
    b.chest.rotation.x = flex * 0.22;
    b.root.position.y += H * (0.06 + 0.11 * Math.abs(Math.cos(ang)));

    // Dramatic stride reach vs gather
    const reach = -flex;
    b.FL_upper.rotation.x = -0.78 * reach - 0.08;
    b.FR_upper.rotation.x = -0.66 * reach - 0.12;
    b.FL_lower.rotation.x = 0.95 * Math.max(0, flex) - 0.18 * Math.max(0, -flex);
    b.FR_lower.rotation.x = 0.88 * Math.max(0, flex) - 0.15 * Math.max(0, -flex);

    b.BL_upper.rotation.x = 0.82 * reach + 0.06;
    b.BR_upper.rotation.x = 0.70 * reach + 0.10;
    b.BL_lower.rotation.x = 0.85 * Math.max(0, flex) - 0.22 * Math.max(0, -flex);
    b.BR_lower.rotation.x = 0.80 * Math.max(0, flex) - 0.18 * Math.max(0, -flex);

    // Gyro head + extended whip tail
    const pitch = b.pelvis.rotation.x + b.spineMid.rotation.x + b.chest.rotation.x;
    b.neck.rotation.x = -pitch * 0.65;
    b.head.rotation.x = -pitch * 0.30;
    b.tail1.rotation.x = -flex * 0.45 + 0.20;
    b.tail2.rotation.x = -Math.sin(ang - 0.4) * 0.50;
    b.tail3.rotation.x = -Math.sin(ang - 0.8) * 0.55;
    footContacts = { FL: false, FR: false, BL: false, BR: false };
  } else if (mode === 'stumble_overheat') {
    const dur = opts.duration ?? 2.8;
    const u = clamp(opts.progress ?? (t / dur), 0, 1);
    // Decelerating erratic cadence
    const integratedPhase = t * lerp(2.2, 0.9, u);
    phase = ((integratedPhase) % 1.0 + 1.0) % 1.0;

    // Fading gallop amplitude + buckle
    const amp = lerp(0.72, 0.24, u);
    applyGallopPose(rig, phase, amp, 0.5);

    const wobble = Math.sin(t * 7.2) * 0.12 * (0.4 + u);
    const buckle = smoothstep(0.45, 0.95, u);
    b.root.position.y = -H * 0.08 * buckle + Math.abs(Math.sin(t * 5.0)) * H * 0.02;
    b.pelvis.rotation.z += wobble;
    b.chest.rotation.z -= wobble * 0.8;

    // Head drooping & open panting jaw
    b.neck.rotation.x = lerp(0.22, 0.52, u);
    b.head.rotation.x = lerp(0.12, 0.34, u);
    b.head.rotation.z = wobble * 0.9;
    jawOpen = 0.45 + 0.35 * (0.5 + 0.5 * Math.sin(t * 14.0));
    b.jaw.rotation.x = jawOpen * 0.38;

    // Partial forelimb/hindlimb buckle
    b.FL_upper.rotation.x -= 0.28 * buckle;
    b.FL_lower.rotation.x += 0.65 * buckle;
    b.BR_upper.rotation.x += 0.25 * buckle;
    b.BR_lower.rotation.x += 0.55 * buckle;
    b.tail1.rotation.x = -0.35 * (0.5 + u);
  } else if (mode === 'collapse_pant') {
    const dur = opts.duration ?? 3.0;
    const u = clamp(opts.progress ?? (t / dur), 0, 1);
    const settle = opts.immediate ? 1.0 : smoothstep(0.0, 0.26, u);
    phase = ((t * 2.5) % 1.0 + 1.0) % 1.0;

    // Lower body onto grass so belly/chest & folded forearms rest cleanly ON y=0 (never clipped below!)
    const dropY = bellyY * 0.84;
    b.root.position.y -= dropY * settle;
    b.pelvis.rotation.z = 0.14 * settle; // slight relaxed flank rest

    // Forearms extend horizontally forward along grass (net angle ~ -1.48 rad keeps paws at y >= 0.04!)
    b.FL_upper.rotation.x = -1.06 * settle;
    b.FL_lower.rotation.x = -0.40 * settle;
    b.FL_upper.rotation.z = -0.16 * settle;
    b.FR_upper.rotation.x = -1.02 * settle;
    b.FR_lower.rotation.x = -0.42 * settle;
    b.FR_upper.rotation.z = 0.16 * settle;

    // Hind legs tuck cleanly forward & outward onto grass (natural bend without ankle crease)
    b.BL_upper.rotation.x = -1.04 * settle;
    b.BL_lower.rotation.x = 1.86 * settle;
    b.BL_upper.rotation.z = -0.24 * settle;
    b.BR_upper.rotation.x = -0.98 * settle;
    b.BR_lower.rotation.x = 1.80 * settle;
    b.BR_upper.rotation.z = 0.20 * settle;

    // Heavy ~2.5 Hz ribcage panting heaves
    const pant = Math.sin(t * 2.5 * tau);
    const pant01 = 0.5 + 0.5 * pant;
    b.chest.scale.set(1.0 + pant * 0.06, 1.0 + pant * 0.072, 1.0 + pant * 0.02);
    b.spineMid.scale.set(1.0 + pant * 0.045, 1.0 + pant * 0.056, 1.0);
    b.chest.rotation.x = 0.08 * settle - pant * 0.045;
    b.spineMid.rotation.x = 0.06 * settle + pant * 0.025;

    // Exhausted low head + open-mouth panting for breath mist
    b.neck.rotation.x = 0.44 * settle + pant * 0.035;
    b.head.rotation.x = -0.22 * settle - pant * 0.03;
    b.head.rotation.y = Math.sin(t * 0.9) * 0.06;
    jawOpen = 0.35 + 0.65 * pant01;
    b.jaw.rotation.x = jawOpen * 0.44;

    // Limp tail resting on grass with weak tip twitch
    b.tail1.rotation.x = -0.18 * settle;
    b.tail2.rotation.x = 0.12 * settle;
    b.tail3.rotation.y = Math.sin(t * 2.1) * 0.12;
  } else if (mode === 'scramble_flee') {
    const dur = opts.duration ?? 2.6;
    const u = clamp(opts.progress ?? (t / dur), 0, 1);
    phase = u;

    if (u < 0.38) {
      // Phase 1: Push up off grass on shaking legs
      const p = smoothstep(0.0, 0.38, u);
      const shake = Math.sin(t * 36.0) * 0.06 * (1.0 - p * 0.4);
      const dropY = bellyY * 0.88 * (1.0 - p);
      b.root.position.y -= dropY;
      b.root.rotation.z = shake;
      b.FL_upper.rotation.x = lerp(-1.08, -0.28, p) + shake;
      b.FL_lower.rotation.x = lerp(1.95, 0.35, p);
      b.FR_upper.rotation.x = lerp(-1.02, -0.18, p) - shake;
      b.FR_lower.rotation.x = lerp(1.88, 0.28, p);
      b.BL_upper.rotation.x = lerp(-1.12, 0.12, p);
      b.BL_lower.rotation.x = lerp(2.02, 0.42, p);
      b.BR_upper.rotation.x = lerp(-1.06, 0.20, p);
      b.BR_lower.rotation.x = lerp(1.95, 0.36, p);
      b.neck.rotation.x = lerp(0.42, -0.12, p);
      b.head.rotation.x = lerp(-0.20, 0.05, p);
      b.head.rotation.y = lerp(0.0, -0.45, p); // glancing toward threat then escape vector
    } else if (u < 0.62) {
      // Phase 2: Sharp pivot turn & lean
      const p = smoothstep(0.38, 0.62, u);
      b.root.rotation.y = lerp(0, -1.15, p);
      b.pelvis.rotation.z = -0.26 * Math.sin(p * Math.PI);
      b.spineMid.rotation.y = -0.35 * Math.sin(p * Math.PI);
      b.chest.rotation.x = 0.16 * Math.sin(p * Math.PI);
      b.BL_upper.rotation.x = 0.48 * p;
      b.BR_upper.rotation.x = -0.35 * p;
      b.FL_upper.rotation.x = -0.55 * p;
      b.FR_upper.rotation.x = 0.25 * p;
      b.tail1.rotation.y = 0.45 * Math.sin(p * Math.PI);
      b.tail2.rotation.y = 0.55 * Math.sin(p * Math.PI);
      pawStrike = Math.abs(p - 0.5) < 0.08;
    } else {
      // Phase 3: Explosive sprint launch
      const p = smoothstep(0.62, 1.0, u);
      const gp = ((t * 3.4) % 1.0 + 1.0) % 1.0;
      const res = applyGallopPose(rig, gp, lerp(0.75, 1.08, p), 1.15);
      b.root.rotation.y = -1.15;
      b.root.position.z -= L * 1.4 * p * p; // sprint surge along turned direction? Move in root local +Z!
      // Wait: root.rotation.y rotates root's +Z! Moving root.position along turned heading:
      const heading = b.root.rotation.y;
      b.root.position.z = 0;
      b.root.position.x += Math.sin(heading) * L * 1.6 * p * p;
      b.root.position.z += Math.cos(heading) * L * 1.6 * p * p;
      pawStrike = res.pawStrike;
      footContacts = res.footContacts;
    }
  } else if (mode === 'lion_stalk') {
    const walkHz = opts.walkHz ?? 0.85;
    phase = ((t * walkHz) % 1.0 + 1.0) % 1.0;
    const a = phase * tau;

    // Low predatory shoulder crouch (proportional leg bend keeps paws on y=0!)
    b.root.position.y -= H * 0.045;
    b.chest.rotation.x = 0.14 + Math.sin(a * 2.0) * 0.035;
    b.spineMid.rotation.x = -0.06 + Math.cos(a * 2.0) * 0.03;
    b.pelvis.rotation.x = -0.04;

    // Lateral shoulder roll during stealth prowl
    b.chest.rotation.z = Math.sin(a) * 0.055;
    b.pelvis.rotation.z = -Math.sin(a) * 0.045;

    // Predatory 4-leg alternating walk cycle (BL -> FL -> BR -> FR)
    const walkOffsets = { BL: 0.0, FL: 0.25, BR: 0.50, FR: 0.75 };
    footContacts = {};
    for (const [prefix, off] of Object.entries(walkOffsets)) {
      const lp = (phase + off) % 1.0;
      const la = lp * tau;
      const isFront = prefix[0] === 'F';
      const upper = b[`${prefix}_upper`];
      const lower = b[`${prefix}_lower`];
      upper.rotation.x = -Math.sin(la) * 0.36 + (isFront ? -0.18 : -0.12);
      const lift = Math.max(0, Math.cos(la));
      lower.rotation.x = (isFront ? 0.52 : 0.48) * lift + 0.28;
      footContacts[prefix] = lp > 0.22 && lp < 0.72;
      if (Math.abs(lp - 0.24) < 0.04) pawStrike = true;
    }

    // Menacing locked-forward low head bob
    b.neck.rotation.x = 0.32 - Math.sin(a * 2.0) * 0.04;
    b.head.rotation.x = -0.28 + Math.sin(a * 2.0) * 0.025;
    b.head.rotation.y = Math.sin(t * 0.7) * 0.06;

    // Slow sinuous twitching tail tip
    b.tail1.rotation.x = -0.20 + Math.sin(t * 1.1) * 0.05;
    b.tail1.rotation.y = Math.sin(t * 1.4) * 0.10;
    b.tail2.rotation.y = Math.sin(t * 1.4 - 0.9) * 0.22;
    b.tail3.rotation.y = Math.sin(t * 3.8) * 0.34;
    b.tail3.rotation.x = 0.18 + Math.cos(t * 2.6) * 0.14;
  }

  rig.updateBoneTransforms();

  return {
    mode,
    t,
    phase,
    pawStrike,
    footContacts,
    jawOpen,
  };
}
