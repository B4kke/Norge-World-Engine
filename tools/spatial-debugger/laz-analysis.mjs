/** LAZ point cloud analysis for NWE spatial debugger. */
import {openLas} from 'las-laz-js';

/** Parse LAZ file header and basic statistics. */
export async function analyzeLaz(filePath, options={}){
  const {maxPoints=100000,region}=options;
  const reader=await openLas(filePath);
  const header=reader.header;

  const info={
    filePath,
    version:header.version,
    format:header.pointFormatId,
    pointCount:header.numberOfPoints,
    scale:[header.scale[0],header.scale[1],header.scale[2]],
    offset:[header.offset[0],header.offset[1],header.offset[2]],
    bounds:{
      min:[header.mins[0],header.mins[1],header.mins[2]],
      max:[header.maxs[0],header.maxs[1],header.maxs[2]]
    },
    vlrCount:header.vlrs?.length??0,
    evlrCount:header.evlrs?.length??0,
  };

  if(region){
    const [minX,minY,maxX,maxY]=region;
    info.regionFilter={minX,minY,maxX,maxY};
  }

  let pointsRead=0;
  const classCounts={};
  const intensityStats={min:Infinity,max:-Infinity,sum:0,count:0};
  const returnStats={};
  const xyz=[];

  for await(const point of reader){
    if(maxPoints&&pointsRead>=maxPoints)break;
    pointsRead++;

    const x=point[0], y=point[1], z=point[2];
    if(region){
      if(x<region[0]||x>region[2]||y<region[1]||y>region[3])continue;
    }

    xyz.push([x,y,z]);

    // Classification is typically at index 8 for format 0-5
    const cls=point[8];
    if(Number.isInteger(cls)){
      classCounts[cls]=(classCounts[cls]||0)+1;
    }

    // Intensity is typically at index 7
    const intensity=point[7];
    if(Number.isFinite(intensity)){
      intensityStats.min=Math.min(intensityStats.min,intensity);
      intensityStats.max=Math.max(intensityStats.max,intensity);
      intensityStats.sum+=intensity;
      intensityStats.count++;
    }

    // Return number is typically at index 9 (bits 0-3)
    const ret=point[9]&0x0F;
    if(ret>0){
      returnStats[ret]=(returnStats[ret]||0)+1;
    }
  }

  reader.close();

  if(intensityStats.count===0){
    intensityStats.min=null;intensityStats.max=null;intensityStats.mean=null;
  }else{
    intensityStats.mean=intensityStats.sum/intensityStats.count;
  }

  return {
    ...info,
    pointsAnalyzed:pointsRead,
    classCounts,
    intensityStats,
    returnStats,
    samplePoints:xyz.slice(0,100),
  };
}

/** Compare two LAZ files (basic metadata comparison). */
export async function compareLaz(fileA,fileB){
  const [a,b]=await Promise.all([analyzeLaz(fileA,{maxPoints:10000}),analyzeLaz(fileB,{maxPoints:10000})]);
  return {
    pointCount:{a:a.pointCount,b:b.pointCount,delta:a.pointCount-b.pointCount},
    bounds:{a:a.bounds,b:b.bounds},
    scale:{a:a.scale,b:b.scale,same:JSON.stringify(a.scale)===JSON.stringify(b.scale)},
    offset:{a:a.offset,b:b.offset},
    classCounts:{a:a.classCounts,b:b.classCounts},
    intensityStats:{a:a.intensityStats,b:b.intensityStats},
    returnStats:{a:a.returnStats,b:b.returnStats},
    vlrCount:{a:a.vlrCount,b:b.vlrCount},
  };
}

/** Extract point density grid from LAZ. */
export async function lazDensityGrid(filePath, cellSize=10, maxPoints=500000){
  const reader=await openLas(filePath);
  const header=reader.header;

  const minX=header.mins[0], maxX=header.maxs[0];
  const minY=header.mins[1], maxY=header.maxs[1];
  const cols=Math.ceil((maxX-minX)/cellSize);
  const rows=Math.ceil((maxY-minY)/cellSize);

  if(cols*rows>10000){
    reader.close();
    throw Error('Grid too large, increase cell size');
  }

  const grid=new Uint32Array(cols*rows);
  let pointsRead=0;

  for await(const point of reader){
    if(maxPoints&&pointsRead>=maxPoints)break;
    pointsRead++;

    const col=Math.floor((point[0]-minX)/cellSize);
    const row=Math.floor((point[1]-minY)/cellSize);
    if(col>=0&&col<cols&&row>=0&&row<rows){
      grid[row*cols+col]++;
    }
  }

  reader.close();

  const cells=[];
  for(let r=0;r<rows;r++){
    for(let c=0;c<cols;c++){
      const count=grid[r*cols+c];
      if(count>0){
        cells.push({column:c,row:r,count,x:minX+c*cellSize,y:minY+r*cellSize});
      }
    }
  }

  return {
    cellSize,
    cols,rows,
    bounds:{minX,minY,maxX,maxY},
    pointsAnalyzed:pointsRead,
    totalPoints:header.numberOfPoints,
    density:cells.map(c=>c.count),
    cells,
    stats:{
      maxCount:Math.max(...grid),
      meanCount:grid.reduce((a,b)=>a+b,0)/grid.length,
      occupiedCells:cells.length,
    }
  };
}