export function exploreQuality(id, preferMobile = false) {
  const tier = ['low','balanced','high','ultra'].includes(id) ? id : preferMobile ? 'balanced' : 'high';
  const index = ['low','balanced','high','ultra'].indexOf(tier);
  return {
    tier, samples: [0,2,4,4][index], compact: index < 2, grassRadius: [23,36,48,62][index],
    grassPerCell: [52,76,104,124][index], canopyPlanes: index < 2 ? 2 : 3,
    trunkRadius: [0,42,75,100][index], trunkBudget: [0,210,430,560][index],
  };
}

export function exploreEffects(tier, backend, requested) {
  return requested===true && backend==='WebGPU' && (tier==='high'||tier==='ultra');
}
