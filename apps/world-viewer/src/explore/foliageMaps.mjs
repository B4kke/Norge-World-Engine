import * as T from 'three/webgpu';

export const foliageDigests={
  'spruce-2':'044ea142c2d250efd17be7cb3fec09dbd6a9990079233579cc37b9d5c706e107',
  'spruce-1':'5d53e57078d844bee4110f75dd15f75e8f9a06e830451c20dcb9715c7694d968',
  'spruce-0':'b3f1197257191643ab1d66b30ce76c1bad05867e19a9615e871fbc880fc5a67a',
  'birch-0':'a429c882ca2ae752da8365aee2edbf43750e42ae2ba473c694f1877ae4ecc5f8',
  'birch-1':'0f749a6c9cc935f7b2fa531e4c46fea2f357bbe80890241120fa76abae5686e1',
  'birch-2':'60ad8247a8271151c59e5285e0360c7b9a21d91179462f5e9597c49e461aa435',
  'oak-0':'6025dd252c96942d44dbdd5b3de3b996fe27e12260ac2c9aff5a29c5360580d4',
  'oak-1':'e3f73461500400e3d0f063287b811e7739a31fa48d21f06815446cba43b3a8e1',
  'oak-2':'1bc75141707cc3571867586a21caec62d35c2c22f3380f5b6152fa66859b672a',
  'pine-0':'36bdeeda961adc1821670400d4d6346439cd458b53a504447561a4cc267cf1b6',
  'pine-1':'7d8078568676d8eadedc6d322088a22b4ec42c1b684c0fc7f32239e55c0cea56',
  'pine-2':'c70b506959357227ae7b8389860ecb29d00bf2d9a513ce7edbbc61676b516234',
  branch:'84a1d0089d11be641ba58dae64d902bdeda4695ddb4f3707cf5be7ebdaf810ff',
  spray:'01c231bc2a32097b27dafeaad679ba6d699927d5d9350e10ce5e26ed640b1f10',
  meadow:'59782b21d2e7effb3168738b579c3fc3cdd462725596ef357645557dc9b16a26'
};
export async function foliageMap(checked,name){
  const bytes=await checked('/assets/nature/'+name+'.png',foliageDigests[name]);
  const url=URL.createObjectURL(new Blob([bytes],{type:'image/png'}));
  try{
    const map=await new T.TextureLoader().loadAsync(url);
    map.colorSpace=T.SRGBColorSpace;
    map.flipY=name!=='branch'&&name!=='spray';
    map.anisotropy=4;
    return map;
  }finally{URL.revokeObjectURL(url);}
}
