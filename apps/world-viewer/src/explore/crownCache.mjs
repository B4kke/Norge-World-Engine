// Per-species batches use one or two consecutive instances per crown.
// Keep original draw order, copying only contiguous runs between near trees.
export function crownCache(trees,batches){
  const ordinals=new Uint32Array(trees.length),counts=[0,0,0,0];
  for(const t of trees)ordinals[t.id]=counts[t.kind]++;
  const source=batches.map(mesh=>[mesh.instanceMatrix,mesh.instanceColor].filter(Boolean).map(attr=>({
    attr,data:attr.array.slice()
  })));
  return membership=>{
    const skip=counts.map(()=>[]);
    for(const id of membership.keys())skip[trees[id].kind].push(ordinals[id]);
    for(const [k,ids] of skip.entries()){
      if(!counts[k])continue;
      ids.sort((a,b)=>a-b);
      ids.push(counts[k]);
      for(let i=k*3;i<k*3+3;i++){
        const mesh=batches[i],stride=mesh.instanceMatrix.count/counts[k];
        for(const {attr,data} of source[i]){
          let from=0,to=0;
          const width=stride*attr.itemSize;
          for(const stop of ids){
            if(stop>from)attr.array.set(data.subarray(from*width,stop*width),to*width);
            to+=stop-from;
            from=stop+1;
          }
          mesh.count=to*stride;
          attr.clearUpdateRanges();
          if(mesh.count)attr.addUpdateRange(0,mesh.count*attr.itemSize);
          attr.needsUpdate=true;
        }
      }
    }
  };
}
