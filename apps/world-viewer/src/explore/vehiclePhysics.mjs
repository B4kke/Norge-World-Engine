// Renderer-neutral four-wheel vehicle model (no three.js, no DOM).
// Body frame: x forward, y right, yaw clockwise from grid north (bearing).
// Wheels: 0=FL 1=FR 2=RL 3=RR. Planar state u (forward m/s), v (right m/s),
// r (yaw rad/s, +clockwise); per-wheel spin omega, slip ratio kappa,
// lateral/longitudinal tire force states with relaxation lag; sprung-mass
// heave/pitch/roll over per-corner springs+ dampers with anti-roll bars.
// Fixed 240 Hz substeps (semi-implicit Euler) make runs deterministic.

const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const finiteOr = (x, fallback) => (Number.isFinite(x) ? x : fallback);
const smoothstep = (x, lo, hi) => {
  const t = clamp((x - lo) / (hi - lo), 0, 1);
  return t * t * (3 - 2 * t);
};
const G = 9.81;
const SUBSTEP = 1 / 240;
const RELAX_LAT = 0.32; // Pacejka relaxation length, order of wheel radius (m)
const RELAX_LON = 0.45;

export const SURFACES = Object.freeze({
  asphalt: Object.freeze({ mu: 0.85, crr: 0.012 }),
  'wet-asphalt': Object.freeze({ mu: 0.55, crr: 0.015 }),
  gravel: Object.freeze({ mu: 0.5, crr: 0.045 }),
  offroad: Object.freeze({ mu: 0.42, crr: 0.07 }),
  snow: Object.freeze({ mu: 0.25, crr: 0.03 }),
});

// Preserve named presets for callers without a continuous weather signal.
export function roadConditions(name, wetness) {
  const preset = SURFACES[name];
  if (!preset) throw new RangeError(`unknown surface: ${name}`);
  if (!Number.isFinite(wetness) || (name !== 'asphalt' && name !== 'wet-asphalt')) return preset;
  const dry = SURFACES.asphalt, wet = SURFACES['wet-asphalt'];
  const t = clamp(wetness, 0, 1);
  return { mu: dry.mu + (wet.mu - dry.mu) * t, crr: dry.crr + (wet.crr - dry.crr) * t };
}

export const VEHICLE_MODELS = Object.freeze({
  'electric-fastback': Object.freeze({
    kind: 'ev', drive: 'awd', driveFrontShare: 0.5, mass: 1780, wheelbase: 2.9, frontAxle: 1.38,
    cgHeight: 0.52, yawInertia: 3000, corneringFront: 95000, corneringRear: 95000,
    motorTorque: 560, motorPower: 250000, gearRatio: 9.2, motorRedlineRpm: 16500,
    drivetrainEfficiency: 0.92, wheelRadius: 0.34, wheelInertia: 1.15, rotatingInertia: 0.1,
    trackFront: 1.62, trackRear: 1.64, springFront: 24000, springRear: 22500,
    antiRollFront: 42800, antiRollRear: 35100, lsdGain: 0, lsdMax: 0, camberGain: -0.45, aeroFront: 0.22, aeroRear: 0.3,
    dragArea: 0.62, maxSteerAngle: 0.6, minSteerAngle: 0.055, turbo: false,
  }),
  'executive-sedan': Object.freeze({
    kind: 'ice', drive: 'rwd', mass: 1660, wheelbase: 2.84, frontAxle: 1.36,
    cgHeight: 0.55, yawInertia: 2900, corneringFront: 88000, corneringRear: 88000,
    peakTorque: 320, idleRpm: 750, redlineRpm: 6500, shiftUpRpm: 5800, shiftDownRpm: 1500,
    gearRatios: Object.freeze([3.9, 2.4, 1.65, 1.25, 1.0, 0.82, 0.68]), reverseRatio: 3.6, finalDrive: 3.7,
    drivetrainEfficiency: 0.85, wheelRadius: 0.33, wheelInertia: 1.1, rotatingInertia: 0.22,
    trackFront: 1.6, trackRear: 1.58, springFront: 21000, springRear: 19000,
    antiRollFront: 40000, antiRollRear: 28700, lsdGain: 0, lsdMax: 0, camberGain: -0.5, aeroFront: 0.18, aeroRear: 0.25,
    dragArea: 0.66, maxSteerAngle: 0.62, minSteerAngle: 0.055, turbo: true,
  }),
  'hot-hatchback': Object.freeze({
    kind: 'ice', drive: 'fwd', mass: 1380, wheelbase: 2.56, frontAxle: 1.12,
    cgHeight: 0.56, yawInertia: 2100, corneringFront: 82000, corneringRear: 76000,
    peakTorque: 340, idleRpm: 800, redlineRpm: 6800, shiftUpRpm: 5800, shiftDownRpm: 1600,
    gearRatios: Object.freeze([3.6, 2.1, 1.45, 1.1, 0.88, 0.74, 0.63]), reverseRatio: 3.4, finalDrive: 3.9,
    drivetrainEfficiency: 0.85, wheelRadius: 0.325, wheelInertia: 0.95, rotatingInertia: 0.18,
    trackFront: 1.55, trackRear: 1.52, springFront: 22500, springRear: 19500,
    antiRollFront: 27100, antiRollRear: 18100, lsdGain: 260, lsdMax: 1400, camberGain: -0.6, aeroFront: 0.15, aeroRear: 0.22,
    dragArea: 0.7, maxSteerAngle: 0.64, minSteerAngle: 0.06, turbo: true,
  }),
  'luxury-suv': Object.freeze({
    kind: 'ice', drive: 'awd', driveFrontShare: 0.45, mass: 2120, wheelbase: 2.92, frontAxle: 1.4,
    cgHeight: 0.74, yawInertia: 4200, corneringFront: 105000, corneringRear: 105000,
    peakTorque: 460, idleRpm: 700, redlineRpm: 6200, shiftUpRpm: 5300, shiftDownRpm: 1400,
    gearRatios: Object.freeze([4.1, 2.5, 1.7, 1.3, 1.05, 0.86, 0.72]), reverseRatio: 3.8, finalDrive: 3.6,
    drivetrainEfficiency: 0.83, wheelRadius: 0.36, wheelInertia: 1.5, rotatingInertia: 0.28,
    trackFront: 1.7, trackRear: 1.68, springFront: 23000, springRear: 20500,
    antiRollFront: 46400, antiRollRear: 38000, lsdGain: 160, lsdMax: 1000, camberGain: -0.35, aeroFront: 0.2, aeroRear: 0.3,
    dragArea: 0.95, maxSteerAngle: 0.58, minSteerAngle: 0.05, turbo: true,
  }),
});

export const DEFAULT_VEHICLE = 'executive-sedan';

function resolveParams(idOrParams) {
  let params;
  if (typeof idOrParams === 'string') {
    params = VEHICLE_MODELS[idOrParams];
    if (!params) throw new RangeError(`unknown vehicle model: ${idOrParams}`);
  } else if (idOrParams && typeof idOrParams === 'object') {
    params = { ...VEHICLE_MODELS[DEFAULT_VEHICLE], ...idOrParams };
  } else {
    params = VEHICLE_MODELS[DEFAULT_VEHICLE];
  }
  for (const key of ['mass', 'wheelbase', 'frontAxle', 'cgHeight', 'yawInertia', 'wheelRadius', 'trackFront', 'trackRear', 'springFront', 'springRear']) {
    if (!Number.isFinite(params[key]) || params[key] <= 0) throw new RangeError(`vehicle ${key} must be > 0`);
  }
  if (params.frontAxle >= params.wheelbase) throw new RangeError('frontAxle must be < wheelbase');
  return Object.freeze({ ...params });
}

// Parabola through (0, 0.62), (0.5, 1.0), (1, 0.72) in normalised rpm.
function torqueCurve(rpm, p) {
  const x = clamp((rpm - p.idleRpm) / (p.redlineRpm - p.idleRpm), 0, 1);
  return clamp(0.62 + 1.42 * x - 1.32 * x * x, 0.1, 1.02);
}

// Pacejka Magic Formula shape: y = D*sin{C*atan[Bx - E(Bx - atan(Bx))]}
// with B chosen so the slope at the origin equals slopeAt0 (= B*C*D).
function magic(x, D, slopeAt0, C, E) {
  if (D <= 1) return 0;
  const bx = slopeAt0 / (C * D) * x;
  return D * Math.sin(C * Math.atan(bx - E * (bx - Math.atan(bx))));
}

// Tire grip versus temperature (cold < optimal ~90-110 C < overheated).
function gripTempFactor(T) {
  const pts = [[15, .8], [40, .9], [70, 1.0], [95, 1.06], [115, 1.08], [145, .92], [180, .85]];
  if (T <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    if (T <= pts[i][0]) {
      const [t0, f0] = pts[i - 1], [t1, f1] = pts[i];
      return f0 + (f1 - f0) * (T - t0) / (t1 - t0);
    }
  }
  return pts[pts.length - 1][1];
}
const ALIGN_TRAIL = 0.065;   // caster + pneumatic trail (m)
const SCRUB_RADIUS = 0.012;  // scrub radius (m)
const STEER_COMPLIANCE = 22000; // Nm/rad at road wheel (torsion-bar equiv.)

export function createVehiclePhysics(idOrParams) {
  const p = resolveParams(idOrParams);
  const a = p.frontAxle, L = p.wheelbase, b = L - a, m = p.mass;
  const R = p.wheelRadius, Iw = p.wheelInertia ?? 1.1;
  const ms = m - 4 * 38; // sprung mass (38 kg unsprung per corner)
  const staticFzF = m * G * b / L, staticFzR = m * G * a / L;
  const cornerStatic = [staticFzF / 2, staticFzF / 2, staticFzR / 2, staticFzR / 2];
  const cornerSprung = [ms * b / L / 2, ms * b / L / 2, ms * a / L / 2, ms * a / L / 2];
  const corners = [
    { x: a, y: -p.trackFront / 2, k: p.springFront, track: p.trackFront, arb: p.antiRollFront ?? 0 },
    { x: a, y: p.trackFront / 2, k: p.springFront, track: p.trackFront, arb: p.antiRollFront ?? 0 },
    { x: -b, y: -p.trackRear / 2, k: p.springRear, track: p.trackRear, arb: p.antiRollRear ?? 0 },
    { x: -b, y: p.trackRear / 2, k: p.springRear, track: p.trackRear, arb: p.antiRollRear ?? 0 },
  ];
  corners.forEach((c, i) => { c.c = 2 * 0.32 * Math.sqrt(c.k * cornerSprung[i]); c.static = cornerStatic[i]; });
  const pitchInertia = p.yawInertia * 0.9, rollInertia = ms * 0.3;
  const driven = [p.drive === 'fwd' || p.drive === 'awd', p.drive === 'fwd' || p.drive === 'awd',
    p.drive === 'rwd' || p.drive === 'awd', p.drive === 'rwd' || p.drive === 'awd'];
  const airDensity = 1.225;
  const camberStatic = p.camberStatic ?? -0.018;
  const camberGain = p.camberGain ?? -0.55;
  const camberStiff = p.camberStiffness ?? 12000;
  const bumpSteerGain = p.bumpSteer ?? 0.12;
  const lsdGain = p.lsdGain ?? 0, lsdMax = p.lsdMax ?? 0;

  const state = {
    u: 0, v: 0, r: 0, delta: 0, steerL: 0, steerR: 0, ax: 0, ay: 0,
    rpm: p.kind === 'ice' ? p.idleRpm : 0, gearIndex: 0, gearLabel: p.kind === 'ice' ? 'D1' : 'D',
    driveMode: 'D', shiftTimer: 0, wheelAngle: 0, deltaYaw: 0,
    pitch: 0, roll: 0, pitchRate: 0, rollRate: 0, heave: 0, heaveVel: 0,
    absActive: false, escActive: false, braking: false, handbrake: false,
    driveForce: 0, brakeForce: 0, tireSlip: 0, boost: 0, tcsScale: 1,
    wheelOmega: [0, 0, 0, 0], wheelAngles: [0, 0, 0, 0], kappa: [0, 0, 0, 0],
    fy: [0, 0, 0, 0], fx: [0, 0, 0, 0], fz: [...cornerStatic], wheelDisp: [0, 0, 0, 0],
    absScale: [1, 1, 1, 1], absTimer: [0, 0, 0, 0], brakeT: [0, 0, 0, 0], prevOmega: [0, 0, 0, 0], edl: [false, false, false, false],
    tireTemp: [42, 42, 42, 42], brakeTemp: [90, 90, 90, 90], camber: [camberStatic, camberStatic, camberStatic, camberStatic],
    relEff: [0, 0, 0, 0], escWheel: -1, alignTorque: 0, bumpSteerAngle: 0,
  };
  const prevGround = [0, 0, 0, 0];

  // Speed-sensitive geometric lock plus a high-speed friction ceiling well
  // above steady-state grip: the tires (and ESC) saturate naturally at full
  // lock instead of the rack feeling dead at road speeds.
  function steeringLimit(speedAbs, mu = SURFACES.asphalt.mu) {
    const geometric = p.minSteerAngle + (p.maxSteerAngle - p.minSteerAngle) * Math.exp(-speedAbs / 13);
    const friction = Math.atan(L * 1.6 * mu * G / Math.max(speedAbs * speedAbs, 4));
    return Math.max(0.02, Math.min(geometric, friction));
  }

  // Ackermann split of the centre steering angle (partial at speed).
  function ackermann(delta, speedAbs) {
    if (Math.abs(delta) < 1e-6) return [0, 0];
    const s = Math.sign(delta);
    const radius = L / Math.abs(Math.tan(delta));
    const inner = Math.atan(L / Math.max(0.4, radius - p.trackFront / 2));
    const outer = Math.atan(L / (radius + p.trackFront / 2));
    const ack = clamp(1 - speedAbs / 30, 0.3, 1) * 0.85;
    const base = Math.abs(delta);
    const dInner = s * (base + ack * (inner - base));
    const dOuter = s * (base + ack * (outer - base));
    // delta > 0 = right turn: right wheel is inner.
    return delta > 0 ? [dOuter, dInner] : [dInner, dOuter];
  }

  function reset() {
    Object.assign(state, {
      u: 0, v: 0, r: 0, delta: 0, steerL: 0, steerR: 0, ax: 0, ay: 0,
      rpm: p.kind === 'ice' ? p.idleRpm : 0, gearIndex: 0,
      gearLabel: p.kind === 'ice' ? 'D1' : 'D', driveMode: 'D', shiftTimer: 0,
      wheelAngle: 0, deltaYaw: 0, pitch: 0, roll: 0, pitchRate: 0, rollRate: 0,
      heave: 0, heaveVel: 0, absActive: false, escActive: false, braking: false,
      handbrake: false, driveForce: 0, brakeForce: 0, tireSlip: 0, boost: 0, tcsScale: 1,
      wheelOmega: [0, 0, 0, 0], wheelAngles: [0, 0, 0, 0], kappa: [0, 0, 0, 0],
      fy: [0, 0, 0, 0], fx: [0, 0, 0, 0], fz: [...cornerStatic], wheelDisp: [0, 0, 0, 0],
      absScale: [1, 1, 1, 1], absTimer: [0, 0, 0, 0], brakeT: [0, 0, 0, 0], prevOmega: [0, 0, 0, 0], edl: [false, false, false, false],
      tireTemp: [42, 42, 42, 42], brakeTemp: [90, 90, 90, 90], camber: [camberStatic, camberStatic, camberStatic, camberStatic],
      relEff: [0, 0, 0, 0], escWheel: -1, alignTorque: 0, bumpSteerAngle: 0,
    });
    prevGround.fill(0);
  }

  function halt() {
    state.u = 0; state.v = 0; state.r = 0; state.ax = 0; state.ay = 0;
    state.tireSlip = 0; state.driveForce = 0; state.brakeForce = 0; state.braking = false;
    state.wheelOmega.fill(0); state.prevOmega.fill(0); state.fx.fill(0); state.fy.fill(0); state.kappa.fill(0);
    state.absActive = false; state.escActive = false; state.escWheel = -1;
  }

  function resolveImpact(u,v,turnScale) {
    state.u=u; state.v=v; state.r*=turnScale;
    // Remove pre-impact tire force and match spin to each wheel's new speed.
    for(let i=0;i<4;i++){
      const omega=(u-corners[i].y*state.r)/R;
      state.wheelOmega[i]=state.prevOmega[i]=omega;
    }
    state.fx.fill(0); state.fy.fill(0); state.kappa.fill(0);
    state.tireSlip=0; state.driveForce=0;
  }

  function substep(h, input, surface) {
    const { u } = state;
    const speedAbs = Math.abs(u);
    const throttleIn = clamp(finiteOr(input.throttle, 0), -1, 1);
    const mu = surface.mu;
    const gripScale = input.wheelGrip ?? [1, 1, 1, 1];

    if (Math.abs(u) < 0.4) {
      if (throttleIn < -0.05) state.driveMode = 'R';
      else if (throttleIn > 0.05) state.driveMode = 'D';
    }
    const reverse = state.driveMode === 'R';
    const driveThrottle = clamp(reverse ? -throttleIn : throttleIn, 0, 1);
    const brakePedal = clamp(Math.max(
      finiteOr(input.brake, 0),
      reverse ? throttleIn : -throttleIn,
    ), 0, 1);
    const handbrake = Boolean(input.handbrake);
    state.handbrake = handbrake;

    // --- Steering + Ackermann ---------------------------------------------
    // Aligning torque (trail x lateral force, scrub x longitudinal force)
    // compliantly reduces the achieved angle, as through a torsion bar.
    const alignCorr = clamp((state.alignTorque || 0) / STEER_COMPLIANCE, -0.02, 0.02);
    const steerTarget = clamp(finiteOr(input.steer, 0), -1, 1) * steeringLimit(speedAbs, mu) + alignCorr;
    const steerStep = (steerTarget - state.delta) * (1 - Math.exp(-h * 14));
    state.delta += clamp(steerStep, -3.2 * h, 3.2 * h);
    const delta = state.delta;
    const [steerL, steerR] = ackermann(delta, speedAbs);
    state.steerL = steerL; state.steerR = steerR;
    // Bump steer: rack displacement from front suspension travel (prev. step).
    const bumpExtra = bumpSteerGain * (state.wheelDisp[0] + state.wheelDisp[1]) / 2;
    state.bumpSteerAngle = bumpExtra;
    const wheelDelta = [steerL + bumpExtra, steerR + bumpExtra, 0, 0];

    // --- ESC (early, so its torque cut applies this substep) ---------------
    // Yaw authority comes from braking one wheel (front-outside on
    // oversteer, rear-inside on understeer) rather than a pure moment.
    let escWheel = -1, escTorque = 0;
    state.escActive = false;
    state.escWheel = -1;
    let escCut = 1;
    if (u > 8 && !handbrake) {
      const kus = clamp(m / (L * L) * (b / p.corneringFront - a / p.corneringRear), 0.0001, 0.004);
      const rRefRaw = u * Math.tan(delta) / (L * (1 + kus * u * u));
      const rCap = 0.88 * mu * G / Math.max(u, 2);
      const rRef = clamp(rRefRaw, -rCap, rCap);
      const err = state.r - rRef;
      if (Math.abs(err) > 0.05) {
        const moment = clamp(-err * p.yawInertia * 5, -0.4 * mu * m * G * L, 0.4 * mu * m * G * L);
        const over = Math.abs(state.r) > Math.abs(rRef);
        escWheel = moment > 0 ? (over ? 1 : 3) : (over ? 0 : 2);
        escTorque = Math.abs(moment) / Math.max(0.3, Math.abs(corners[escWheel].y)) * R;
        state.escActive = true;
        state.escWheel = escWheel;
        escCut = 0.45;
      }
    }

    // --- Suspension loads (from body state at substep start) ---------------
    const relIn = input.wheelGroundRel ?? [0, 0, 0, 0];
    const relRaw = [0, 1, 2, 3].map(i => clamp(finiteOr(relIn[i], 0), -0.6, 0.6));
    // Tire enveloping: the effective contact height lags point samples over
    // roughly a contact-patch length of rolling distance.
    const rel = [0, 1, 2, 3].map(i => {
      const ui0 = Math.abs(u - corners[i].y * state.r);
      const rate = ui0 / 0.18 + (1 - smoothstep(speedAbs, 0.8, 3)) * 8;
      state.relEff[i] += (relRaw[i] - state.relEff[i]) * Math.min(1, rate * h);
      return state.relEff[i];
    });
    const aeroDyn = 0.5 * airDensity * u * u;
    const aeroFront = aeroDyn * (p.aeroFront ?? 0), aeroRear = aeroDyn * (p.aeroRear ?? 0);
    const dF = [0, 0, 0, 0], fz = [0, 0, 0, 0];
    for (let i = 0; i < 4; i++) {
      const c = corners[i];
      const bodyTravel = state.heave + state.pitch * c.x + state.roll * c.y;
      const bodyVel = state.heaveVel + state.pitchRate * c.x + state.rollRate * c.y;
      const gVel = (rel[i] - prevGround[i]) / h;
      dF[i] = -c.k * (bodyTravel - rel[i]) - c.c * (bodyVel - gVel);
      const arbForce = (c.y < 0 ? 1 : -1) * (c.arb * state.roll / c.track);
      fz[i] = c.static + dF[i] + arbForce;
      state.wheelDisp[i] = rel[i] - bodyTravel;
    }
    for (let i = 0; i < 4; i++) prevGround[i] = rel[i];

    // --- Powertrain torques -------------------------------------------------
    const drivenOmega = state.wheelOmega.filter((_, i) => driven[i]);
    const omegaMean = drivenOmega.length ? drivenOmega.reduce((s2, x) => s2 + x, 0) / drivenOmega.length : 0;
    const frontShare = p.drive === 'awd' ? (p.driveFrontShare ?? 0.5) : (p.drive === 'fwd' ? 1 : 0);
    let driveTorqueWheel = [0, 0, 0, 0]; // per-wheel drive torque (Nm)
    let reflectedInertia = 0; // added per driven wheel this substep
    let engTorqueWheel = [0, 0, 0, 0];   // engine braking / regen torque per wheel
    if (p.kind === 'ice') {
      const gearRatio = reverse ? -p.reverseRatio : p.gearRatios[state.gearIndex];
      const totalRatio = Math.abs(gearRatio) * p.finalDrive;
      const locked = smoothstep(Math.abs(omegaMean) * R, 0.3, 3.5);
      state.rpm = Math.max(Math.abs(omegaMean) * totalRatio * 60 / (2 * Math.PI),
        p.idleRpm + driveThrottle * 2400 * (1 - locked));
      state.shiftTimer -= h;
      if (!reverse && state.shiftTimer <= 0) {
        if (state.rpm > p.shiftUpRpm && state.gearIndex < p.gearRatios.length - 1) {
          state.gearIndex++; state.shiftTimer = 0.22;
        } else if (state.rpm < p.shiftDownRpm && state.gearIndex > 0 && speedAbs > 2) {
          state.gearIndex--; state.shiftTimer = 0.18;
        }
      }
      const boostTarget = driveThrottle;
      const tau = boostTarget > state.boost ? 0.4 : 0.25;
      state.boost += (boostTarget - state.boost) * (1 - Math.exp(-h / tau));
      const turboFactor = p.turbo ? 0.75 + 0.25 * state.boost : 1;
      const limiter = state.rpm >= p.redlineRpm ? 0
        : state.rpm > p.redlineRpm - 400 ? 1 - (state.rpm - (p.redlineRpm - 400)) / 400 : 1;
      const shiftCut = state.shiftTimer > 0 ? 0.12 : 1;
      let torque = p.peakTorque * torqueCurve(state.rpm, p) * driveThrottle * limiter * shiftCut * turboFactor;
      torque *= escCut;
      // Traction control: cut engine torque when driven slip is excessive.
      const drivenKappas = state.kappa.filter((_, i) => driven[i] && !state.edl[i] && Math.abs(state.wheelOmega[i] * R) > 1.5);
      const maxKappaDriven = drivenKappas.length ? drivenKappas.reduce((s2, x) => s2 + x, 0) / drivenKappas.length : 0;
      if (driveThrottle > 0.02 && maxKappaDriven > 0.3) state.tcsScale = Math.max(0.15, state.tcsScale * Math.exp(-h * 10));
      else if (maxKappaDriven < 0.12) state.tcsScale = Math.min(1, state.tcsScale * Math.exp(h * 2.5));
      torque *= state.tcsScale;
      const totalWheelTorque = Math.sign(gearRatio) * torque * totalRatio * p.drivetrainEfficiency;
      reflectedInertia = (p.rotatingInertia ?? 0.2) * totalRatio * totalRatio * (0.25 + 0.75 * locked) / driven.filter(Boolean).length;
      const axleF = totalWheelTorque * frontShare, axleR = totalWheelTorque * (1 - frontShare);
      driveTorqueWheel = [axleF / 2, axleF / 2, axleR / 2, axleR / 2];
      if (driveThrottle < 0.02 && speedAbs > 0.5) {
        const dragTorque = (6 + state.rpm * 0.006) * totalRatio * p.drivetrainEfficiency;
        const engTotal = -Math.sign(u || 1) * Math.min(dragTorque, mu * (fz[0] + fz[1] + fz[2] + fz[3]) * R * (p.drive === 'fwd' ? 0.5 : p.drive === 'rwd' ? 0.5 : 0.25));
        engTorqueWheel = [engTotal * frontShare / 2, engTotal * frontShare / 2,
          engTotal * (1 - frontShare) / 2, engTotal * (1 - frontShare) / 2];
      }
      if (reverse && speedAbs > 3.5) {
        const f = clamp(1 - (speedAbs - 3.5) / 2.0, 0, 1);
        driveTorqueWheel = driveTorqueWheel.map(t => t * f);
      }
      state.gearLabel = reverse ? 'R' : 'D' + (state.gearIndex + 1);
    } else { // EV
      state.rpm = Math.abs(omegaMean) * p.gearRatio * 60 / (2 * Math.PI);
      const torqueCap = p.motorTorque * p.gearRatio * p.drivetrainEfficiency;
      const powerCap = p.motorPower / Math.max(Math.abs(omegaMean), 1) ;
      const motorLimiter = state.rpm <= p.motorRedlineRpm - 1500 ? 1
        : clamp(1 - (state.rpm - (p.motorRedlineRpm - 1500)) / 1500, 0, 1);
      const drivenKappas = state.kappa.filter((_, i) => driven[i] && !state.edl[i] && Math.abs(state.wheelOmega[i] * R) > 1.5);
      const maxKappaDriven = drivenKappas.length ? drivenKappas.reduce((s2, x) => s2 + x, 0) / drivenKappas.length : 0;
      if (driveThrottle > 0.02 && maxKappaDriven > 0.3) state.tcsScale = Math.max(0.15, state.tcsScale * Math.exp(-h * 10));
      else if (maxKappaDriven < 0.12) state.tcsScale = Math.min(1, state.tcsScale * Math.exp(h * 2.5));
      let total = (reverse ? -1 : 1) * driveThrottle * Math.min(torqueCap, powerCap) * motorLimiter * escCut * state.tcsScale;
      if (reverse && speedAbs > 3.5) total *= clamp(1 - (speedAbs - 3.5) / 2.0, 0, 1);
      driveTorqueWheel = [total * frontShare / 2, total * frontShare / 2,
        total * (1 - frontShare) / 2, total * (1 - frontShare) / 2];
      reflectedInertia = (p.rotatingInertia ?? 0.1) * p.gearRatio * p.gearRatio / driven.filter(Boolean).length;
      if (driveThrottle < 0.02 && speedAbs > 0.5) {
        const fade = clamp(speedAbs / 3, 0, 1);
        const regenForce = Math.min(0.18 * m * G, 60000 / Math.max(speedAbs, 1)) * fade;
        const regenTorque = -Math.sign(u || 1) * regenForce * R;
        engTorqueWheel = [regenTorque * frontShare / 2, regenTorque * frontShare / 2,
          regenTorque * (1 - frontShare) / 2, regenTorque * (1 - frontShare) / 2];
      }
      state.gearLabel = reverse ? 'R' : 'D';
    }

    // Limited-slip differential: transfer torque from the faster-spinning
    // driven wheel to the slower one (viscous-clutch behaviour, capped).
    if (lsdGain > 0) {
      for (const [l, r2] of [[0, 1], [2, 3]]) {
        if (!driven[l] && !driven[r2]) continue;
        const Tl = driveTorqueWheel[l], Tr = driveTorqueWheel[r2];
        if (Tl === 0 && Tr === 0) continue;
        const wl = Math.abs(state.wheelOmega[l]), wr = Math.abs(state.wheelOmega[r2]);
        if (wl === wr) continue;
        const sgn = Math.sign(Tl + Tr) || 1;
        const fast = wl > wr ? l : r2, slow = fast === l ? r2 : l;
        const move = Math.min(lsdMax, lsdGain * Math.abs(wl - wr));
        driveTorqueWheel[fast] -= sgn * move;
        driveTorqueWheel[slow] += sgn * move;
        driveTorqueWheel[fast] = sgn > 0 ? Math.max(0, driveTorqueWheel[fast]) : Math.min(0, driveTorqueWheel[fast]);
      }
    }

    // --- Per-wheel tire forces, brake torques, spin dynamics ----------------
    const wBlend = smoothstep(speedAbs, 0.8, 3.0);
    state.alignTorque = 0;
    let fxTire = 0, fyTire = 0, yawMoment = 0, rollingForce = 0, driveForceSum = 0, brakeForceSum = 0;
    const brakeTorqueCapTotal = 1.15 * m * G * R;
    for (let i = 0; i < 4; i++) {
      const c = corners[i];
      const fzi = Math.max(0, fz[i]);
      state.fz[i] = fzi;
      const muI = mu * clamp(finiteOr(gripScale[i], 1), 0.05, 1.5);
      // Tire load sensitivity: peak friction coefficient falls with load.
      // Tire temperature scales grip (cold < optimal < overheated).
      const muEff = muI * clamp(Math.pow(Math.max(fzi, 1) / c.static, -0.08), 0.8, 1.15) * gripTempFactor(state.tireTemp[i]);
      const ui = u - c.y * state.r;
      const vi = state.v + c.x * state.r;
      const dirSignI = ui >= 0 ? 1 : -1;
      const alpha = Math.atan2(vi, Math.max(Math.abs(ui), 1.0)) - wheelDelta[i] * dirSignI;
      const stiffLat = (i < 2 ? p.corneringFront : p.corneringRear) / 2 *
        Math.pow(clamp(fzi / c.static, 0.4, 1.8), 0.8);
      const fySS = magic(-alpha, muEff * fzi, stiffLat, 2.0, 0.85);
      const latRate = Math.abs(ui) / RELAX_LAT + (1 - wBlend) * 12;
      state.fy[i] += (fySS - state.fy[i]) * Math.min(1, latRate * h);

      const omega = state.wheelOmega[i];
      const surfaceSpeed = omega * R;
      const kappa = (surfaceSpeed - ui) / Math.max(Math.abs(ui), Math.abs(surfaceSpeed), 0.8);
      state.kappa[i] = kappa;
      const dLon = muEff * fzi;
      const fxSS = magic(kappa, dLon, 13 * dLon, 2.0, 0.95);
      const lonRate = Math.max(Math.abs(ui), Math.abs(surfaceSpeed)) / RELAX_LON + (1 - wBlend) * 20;
      state.fx[i] += (fxSS - state.fx[i]) * Math.min(1, lonRate * h);

      // Camber: static + travel gain (SLA-like) + roll compensation + caster
      // gain in turns. Camber thrust has ~no relaxation lag, so it is added
      // after the lagged slip force and before the ellipse.
      const turnDir = Math.sign(delta);
      const isOutside = i < 2 && turnDir !== 0 && Math.sign(c.y) === -turnDir;
      const casterTerm = i < 2 && turnDir !== 0 ? (isOutside ? -0.25 : 0.15) * Math.abs(wheelDelta[i]) : 0;
      const camberOut = camberStatic + camberGain * state.wheelDisp[i]
        + (c.y < 0 ? 1 : -1) * 0.3 * state.roll + casterTerm;
      state.camber[i] = camberOut;
      const camberThrust = camberStiff * camberOut * Math.sign(c.y);

      // Combined-slip ellipse per wheel.
      let fxi = state.fx[i], fyi = state.fy[i] + camberThrust;
      const cap = muEff * fzi;
      const mag = Math.hypot(fxi, fyi);
      if (mag > cap && mag > 0) { const s = cap / mag; fxi *= s; fyi *= s; }

      // Brake torque (service bias, handbrake rear, ABS scale, EDL on driven).
      const isFront = i < 2;
      // EBD: per-wheel demand cap from estimated surface friction and load.
      const fade = clamp(1 - Math.max(0, state.brakeTemp[i] - 520) / 350, 0.4, 1);
      const pedalDemand = Math.min(
        brakePedal * brakeTorqueCapTotal * (isFront ? 0.64 : 0.36) / 2 * state.absScale[i],
        muEff * fzi * R * 1.3) * fade;
      state.brakeT[i] += (pedalDemand - state.brakeT[i]) * Math.min(1, h / 0.045);
      let brakeT = state.brakeT[i];
      if (handbrake && !isFront) brakeT += 0.7 * m * G * R / 2;
      // EDL: latching brake intervention on a spinning driven wheel.
      if (driven[i] && driveThrottle > 0.02) {
        const slipSpeed = surfaceSpeed - ui;
        const partnerOmega = Math.abs(state.wheelOmega[i ^ 1]);
        if (!state.edl[i] && slipSpeed > 0.8 && kappa > 0.2 && Math.abs(omega) > partnerOmega * 1.3 + 2) state.edl[i] = true;
        else if (state.edl[i] && (slipSpeed < 0.4 || Math.abs(omega) < partnerOmega * 1.15 + 1)) state.edl[i] = false;
        if (state.edl[i]) brakeT += clamp(slipSpeed * 1200, 0, Math.abs(driveTorqueWheel[i]) * 1.5 + 600);
      } else state.edl[i] = false;
      if (i === escWheel) brakeT += Math.min(escTorque, muEff * fzi * R * 1.15);
      const omegaSign = omega > 0 ? 1 : omega < 0 ? -1 : 0;
      const netTorque = driveTorqueWheel[i] + engTorqueWheel[i] - omegaSign * brakeT - fxi * R;
      let omegaNew = omega + netTorque / (Iw + (driven[i] ? reflectedInertia : 0)) * h;
      if (((omega > 0 && omegaNew < 0 && driveTorqueWheel[i] >= 0 && engTorqueWheel[i] >= 0) ||
           (omega < 0 && omegaNew > 0 && driveTorqueWheel[i] <= 0 && engTorqueWheel[i] <= 0)) &&
          brakeT > Math.abs(driveTorqueWheel[i] + engTorqueWheel[i])) omegaNew = 0;
      state.wheelOmega[i] = clamp(omegaNew, -450, 450);
      state.wheelAngles[i] += state.wheelOmega[i] * h;

      // ABS per-wheel slip control: slip bands plus wheel-deceleration
      // feedforward (dump pressure early when the wheel races toward lock).
      const omegaDot = (state.wheelOmega[i] - state.prevOmega[i]) / h;
      state.prevOmega[i] = state.wheelOmega[i];
      if (brakePedal > 0.03 && speedAbs > 0.8 && !(handbrake && !isFront)) {
        // Locking is negative slip relative to travel, not to body-forward.
        const brakingSlip=kappa*dirSignI, wheelDecel=omegaDot*dirSignI;
        let rate = 0;
        if (brakingSlip < -0.2) rate = -10;
        else if (brakingSlip < -0.12) rate = -2;
        else if (brakingSlip > -0.07) rate = 6;
        if (wheelDecel < -400 && brakingSlip < -0.08) rate += Math.max(-8, (wheelDecel + 400) * 0.01);
        state.absScale[i] = clamp(state.absScale[i] * Math.exp(rate * h), 0.1, 1);
      } else if (brakePedal <= 0.03) state.absScale[i] = Math.min(1, state.absScale[i] * Math.exp(h * 8));

      if (i < 2) state.alignTorque += -ALIGN_TRAIL * fyi - Math.sign(c.y) * SCRUB_RADIUS * fxi;
      // Tire heating from slip + rolling flexing, cooling to ambient.
      const slipPower = Math.abs(fxi * (surfaceSpeed - ui)) + Math.abs(fyi * vi);
      state.tireTemp[i] = clamp(state.tireTemp[i]
        + ((slipPower + surface.crr * fzi * Math.abs(ui) * 0.55) * 0.0022
          - (state.tireTemp[i] - 25) * (0.002 + 0.0012 * Math.abs(ui))) * h, 15, 170);
      // Brake heating from friction power, cooling by airflow.
      state.brakeTemp[i] = clamp(state.brakeTemp[i]
        + (brakeT * Math.abs(state.wheelOmega[i]) * (i < 2 ? 1 / 4500 : 1 / 3000)
          - (state.brakeTemp[i] - 20) * (0.0015 + 0.0018 * Math.abs(ui))) * h, 15, 900);

      fxTire += fxi; fyTire += fyi;
      yawMoment += c.x * fyi - c.y * fxi;
      rollingForce += -surface.crr * fzi * Math.sign(ui);
      driveForceSum += fxi;
      brakeForceSum += Math.abs(brakeT) / R;
    }
    state.absActive = brakePedal > 0.02 && speedAbs > 1 && state.absScale.some(s => s < 0.98);
    state.driveForce = driveForceSum;
    state.brakeForce = brakeForceSum;
    state.braking = (brakePedal > 0.04 || (p.kind === 'ev' && driveThrottle < 0.02 && speedAbs > 1 && engTorqueWheel.some(t => t !== 0))) && speedAbs > 0.3;

    const rDyn = yawMoment / p.yawInertia;
    const vDyn = fyTire / m - u * state.r;
    const rKin = u * Math.tan(delta) / L;
    const rDot = wBlend * rDyn + (1 - wBlend) * (rKin - state.r) * 6;
    const vDot = wBlend * vDyn + (1 - wBlend) * (0 - state.v) * 8;

    // --- Longitudinal integration -------------------------------------------
    const grade = clamp(finiteOr(input.grade, 0), -0.6, 0.6);
    const gradeForce = -m * G * grade;
    const aeroForce = -0.5 * airDensity * p.dragArea * u * speedAbs;
    const propulsive = fxTire + gradeForce;
    const resistiveStatic = surface.crr * m * G * Math.sqrt(Math.max(0, 1 - grade * grade));
    const uBefore = state.u;
    if (u === 0) {
      if (Math.abs(propulsive) > resistiveStatic + 0.004 * m * G) {
        state.u = (propulsive - Math.sign(propulsive) * resistiveStatic) / m * h;
      }
    } else {
      const uNew = u + (propulsive + rollingForce + aeroForce + state.v * state.r) / m * h;
      const crossing = uNew * u <= 0;
      state.u = crossing && ((driveThrottle < 0.02 && Math.abs(uNew) < 0.08) || Math.abs(propulsive) <= resistiveStatic)
        ? 0 : uNew;
    }
    const instAx = h > 0 ? (state.u - uBefore) / h : 0;
    state.ax += (instAx - state.ax) * (1 - Math.exp(-h * 8));

    state.v += vDot * h;
    state.r += rDot * h;
    if (speedAbs < 0.05 && Math.abs(state.u) < 0.05) { state.v *= 0.8; state.r *= 0.8; }
    state.tireSlip = Math.max(...state.kappa.map(Math.abs))*smoothstep(speedAbs,1.5,4);
    state.deltaYaw += state.r * h;
    state.wheelAngle += state.u / R * h;
    const instAy = state.u * state.r;
    state.ay += (instAy - state.ay) * (1 - Math.exp(-h * 8));

    // --- Sprung-mass heave/pitch/roll ---------------------------------------
    let forceHeave = -(aeroFront + aeroRear);
    let momentPitch = fxTire * p.cgHeight - aeroFront * a + aeroRear * b;
    let momentRoll = fyTire * p.cgHeight - ((p.antiRollFront ?? 0) + (p.antiRollRear ?? 0)) * state.roll;
    for (let i = 0; i < 4; i++) {
      forceHeave += dF[i];
      momentPitch += corners[i].x * dF[i];
      momentRoll += corners[i].y * dF[i];
    }
    state.heaveVel += forceHeave / ms * h;
    state.heave += state.heaveVel * h;
    state.pitchRate += momentPitch / pitchInertia * h;
    state.pitch += state.pitchRate * h;
    state.rollRate += momentRoll / rollInertia * h;
    state.roll += state.rollRate * h;
  }

  function step(dtSeconds, input = {}) {
    const dt = clamp(finiteOr(dtSeconds, 0), 0, 0.1);
    state.deltaYaw = 0;
    if (dt <= 0) return state;
    const surfaceName = input.surface ?? 'asphalt';
    const surface = roadConditions(surfaceName, input.wetness);
    const steps = clamp(Math.ceil(dt / SUBSTEP), 1, 64);
    const h = dt / steps;
    for (let i = 0; i < steps; i++) substep(h, input, surface);
    return state;
  }

  return { state, step, reset, halt, resolveImpact, steeringLimit, params: p };
}
