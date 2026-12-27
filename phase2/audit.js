// Asset catalogue and alignment checks for this specific Open Cadet release.
const fs=require('fs'),path=require('path'),crypto=require('crypto')
const {createCanvas}=require('@napi-rs/canvas')
const {out,images,groups,palette,depths}=require('./dat')
const {decode,dir,name}=require('./extract')
const png=path.join(out,'png')
fs.mkdirSync(png,{recursive:true})
let covered=0,mismatch=0,invalidStride=0,invalidSize=0,white=0,unused=0,clipped=[]
const audit=images.map(a=>{
  const {id,w,h,x,y,stride}=a
  const d=depths.find(d=>d.id===id)
  if(stride!==Math.ceil(w/4)*4)invalidStride++
  if(d&&(d.w!==w||d.h!==h))invalidSize++
  const count=new Array(256).fill(0)
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const b=a.pixels[j*stride+i]; count[b]++
    if(b===255)white++
    if(b>=246&&b<255)unused++
    if(d && id!==107){
      const z=d.pixels.readUInt16LE((j*d.stride+i)*2)
      if((z===65535)!==(b===0))mismatch++
      covered++
    }
  }
  if(id>=115&&(x-137<0||x-137+w>365||y-2<0||y-2+h>416))clipped.push(id)
  return {id,name:a.name,w,h,x,y,stride,depth:!!d,clear:count[0],white:count[255],
    digest:crypto.createHash('sha256').update(a.pixels).digest('hex')}
})
const digitImages=new Set(audit.filter(a=>a.id>=5&&a.id<=14).map(a=>a.digest))
const pivots=[]
for(const [id,points] of [[355,[[132,384],[163,407],[163,362]]],[363,[[233,384],[202,407],[202,362]]]]){
  // Projected coordinates come from loader attributes 800/801/802; the third
  // component is radius, not a world-space elevation.
  for(let i=0;i<8;i++){
    const a=images.find(a=>a.id===id+i)
    const inside=([x,y])=>{
      const u=x-a.x+137,v=y-a.y+2
      return u>=0&&u<a.w&&v>=0&&v<a.h&&a.pixels[(a.h-1-v)*a.stride+u]!==0
    }
    pivots.push({id:a.id,pivot:inside(points[0]),tip:(i===0||i===7)?inside(points[i===0?1:2]):null})
  }
}
const summary={groups:groups.length,images:images.length,depths:depths.length,digitImages:digitImages.size,
  covered,mismatch,invalidStride,invalidSize,white,unused,clipped,pivots}
fs.writeFileSync(path.join(dir,'audit.json'),JSON.stringify({summary,audit},null,2))
console.log(summary)
if(invalidSize||invalidStride||mismatch)throw Error('unexpected DAT layout')
for(const [id,file] of [[107,'table'],[114,'ball'],[355,'left'],[363,'right'],[372,'bumper'],
    [373,'hit'],[432,'target'],[473,'plunger'],[2,'panel']]){
  const a=images.find(a=>a.id===id)
  const ratio=a.w>100?4:16
  const src=decode(a),c=createCanvas(a.w*ratio,a.h*ratio),ctx=c.getContext('2d')
  ctx.imageSmoothingEnabled=false
  ctx.drawImage(src,0,0,c.width,c.height)
  fs.writeFileSync(path.join(png,file+'.png'),c.toBuffer('image/png'))
}
