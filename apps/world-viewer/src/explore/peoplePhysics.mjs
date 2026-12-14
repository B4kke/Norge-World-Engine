// Verlet ragdoll skeleton for pedestrians (pure JS, no three.js/DOM).
// Particles are named joints in world metres [x,y,z]; bones are distance
// constraints whose rest lengths are measured from the pose at init, so the
// same solver fits every cast body. Ground height is supplied by the caller
// (the viewer's terrain sampler), keeping this module renderer-neutral.

export const JOINTS = [
  'pelvis', 'chest', 'head',
  'shoulderL', 'elbowL', 'handL', 'shoulderR', 'elbowR', 'handR',
  'hipL', 'kneeL', 'ankleL', 'toeL', 'hipR', 'kneeR', 'ankleR', 'toeR',
];

const BONES = [
  // Brace the shoulders against the opposite hips. Without these diagonals
  // the shoulder girdle can fold through the pelvis on a hard landing.
  ['shoulderL','hipR'], ['shoulderR','hipL'], ['pelvis','shoulderL'], ['pelvis','shoulderR'],
  ['head','shoulderL'], ['head','shoulderR'],
  ['pelvis', 'chest'], ['chest', 'head'],
  ['chest', 'shoulderL'], ['chest', 'shoulderR'], ['shoulderL', 'shoulderR'],
  ['shoulderL', 'elbowL'], ['elbowL', 'handL'],
  ['shoulderR', 'elbowR'], ['elbowR', 'handR'],
  ['pelvis', 'hipL'], ['pelvis', 'hipR'], ['hipL', 'hipR'],
  ['chest', 'hipL'], ['chest', 'hipR'],
  ['hipL', 'kneeL'], ['kneeL', 'ankleL'], ['ankleL', 'toeL'],
  ['hipR', 'kneeR'], ['kneeR', 'ankleR'], ['ankleR', 'toeR'],
];

const RADII = {
  pelvis: 0.13, chest: 0.14, head: 0.115,
  shoulderL: 0.075, elbowL: 0.06, handL: 0.05,
  shoulderR: 0.075, elbowR: 0.06, handR: 0.05,
  hipL: 0.085, kneeL: 0.065, ankleL: 0.055, toeL: 0.045,
  hipR: 0.085, kneeR: 0.065, ankleR: 0.055, toeR: 0.045,
};

const INDEX = new Map(JOINTS.map((name, i) => [name, i]));
const SUBSTEP = 1 / 240;

export function createRagdoll(ground = () => 0, fits = null) {
  const pos = JOINTS.map(() => [0, 0, 0]);
  const prev = JOINTS.map(() => [0, 0, 0]);
  let lengths = [];
  let remainder = 0;

  function init(joints, velocity = [0, 0, 0]) {
    for (let i = 0; i < JOINTS.length; i++) {
      const p = joints[JOINTS[i]];
      if (!p) throw new Error('ragdoll joint missing: ' + JOINTS[i]);
      pos[i] = [p[0], p[1], p[2]];
      prev[i] = [p[0] - velocity[0] * SUBSTEP, p[1] - velocity[1] * SUBSTEP, p[2] - velocity[2] * SUBSTEP];
    }
    remainder=0;
    lengths = BONES.map(([a, b]) => {
      const pa = pos[INDEX.get(a)], pb = pos[INDEX.get(b)];
      return Math.hypot(pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]);
    });
  }

  function integrate(h) {
    const damp = 1 - 1.1 * h;
    const g = -9.81 * h * h;
    for (let i = 0; i < JOINTS.length; i++) {
      const p = pos[i], q = prev[i];
      const nx = p[0] + (p[0] - q[0]) * damp;
      const ny = p[1] + (p[1] - q[1]) * damp + g;
      const nz = p[2] + (p[2] - q[2]) * damp;
      q[0] = p[0]; q[1] = p[1]; q[2] = p[2];
      p[0] = nx; p[1] = ny; p[2] = nz;
    }
  }

  function satisfy() {
    for (let b = 0; b < BONES.length; b++) {
      const ia = INDEX.get(BONES[b][0]), ib = INDEX.get(BONES[b][1]);
      const pa = pos[ia], pb = pos[ib];
      let dx = pb[0] - pa[0], dy = pb[1] - pa[1], dz = pb[2] - pa[2];
      const d = Math.hypot(dx, dy, dz);
      if (d < 1e-9) continue;
      const diff = (d - lengths[b]) / d * 0.5;
      dx *= diff; dy *= diff; dz *= diff;
      pa[0] += dx; pa[1] += dy; pa[2] += dz;
      pb[0] -= dx; pb[1] -= dy; pb[2] -= dz;
    }
  }

  // Keep the knees and boots on their own side of the moving hip axis.
  // Unlike a rigid spacer this still permits different fore/aft positions.
  function separateLegs(){
    const left=pos[INDEX.get('hipL')],right=pos[INDEX.get('hipR')];
    const x=left[0]-right[0], y=left[1]-right[1], z=left[2]-right[2];
    const width=Math.hypot(x,y,z);
    if(width<1e-7)return;
    for(const joint of ['knee','ankle']){
      const a=pos[INDEX.get(joint+'L')],b=pos[INDEX.get(joint+'R')];
      const gap=((a[0]-b[0])*x+(a[1]-b[1])*y+(a[2]-b[2])*z)/width;
      const push=(Math.min(width*.72,.12)-gap)/2/width;
      if(push<=0)continue;
      a[0]+=push*x; a[1]+=push*y; a[2]+=push*z;
      b[0]-=push*x; b[1]-=push*y; b[2]-=push*z;
    }
  }

  function collideGround() {
    for (let i = 0; i < JOINTS.length; i++) {
      const p = pos[i], q = prev[i];
      if(fits && !fits(p[0],p[2],i===0?.32:RADII[JOINTS[i]])){
        p[0]=q[0]; p[2]=q[2];
      }
      const floor = ground(p[0], p[2]) + RADII[JOINTS[i]];
      if (p[1] < floor) {
        p[1] = floor;
        // Ground friction: bleed tangential velocity while in contact.
        q[0] += (p[0] - q[0]) * 0.18;
        q[2] += (p[2] - q[2]) * 0.18;
        if (q[1] > p[1]) q[1] = p[1];
      }
    }
  }

  return {
    init,
    step(dtSeconds) {
      remainder+=Number.isFinite(dtSeconds)?Math.max(0,Math.min(dtSeconds,.15)):0;
      // Verlet velocities are displacements per fixed tick.
      while (remainder+1e-10>=SUBSTEP && lengths.length) {
        remainder-=SUBSTEP;
        integrate(SUBSTEP);
        for (let it = 0; it < 5; it++){ satisfy(); separateLegs(); }
        collideGround();
      }
    },
    positions() {
      const out = {};
      for (let i = 0; i < JOINTS.length; i++) out[JOINTS[i]] = [...pos[i]];
      return out;
    },
    maxSpeed() {
      let m = 0;
      for (let i = 0; i < JOINTS.length; i++) {
        const dx = (pos[i][0] - prev[i][0]) / SUBSTEP;
        const dy = (pos[i][1] - prev[i][1]) / SUBSTEP;
        const dz = (pos[i][2] - prev[i][2]) / SUBSTEP;
        m = Math.max(m, Math.hypot(dx, dy, dz));
      }
      return m;
    },
    boneLengths: () => [...lengths],
  };
}
