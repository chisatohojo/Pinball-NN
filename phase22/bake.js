// Generate the display cache only. No changes to indexed bitmaps or physics.
const fs=require('fs'),path=require('path')
const {root,images,depths,groups}=require('../phase2/dat')
const {decode}=require('../phase2/extract')
const {createCanvas}=require('../phase2/node_modules/@napi-rs/canvas')
const dir=path.join(root,process.argv.includes('--for-23')?'out23':'out22')
fs.mkdirSync(dir,{recursive:true})
const env=fs.readFileSync(path.join(__dirname,'studio.lut'))
const table=images.find(a=>a.id===107)
const img=a=>decode(a).getContext('2d').getImageData(0,0,a.w,a.h)
const deck=img(table)
const plate=deck.data.slice()
const offset=(x,y)=>4*(y*table.w+x)
const empty=(x,y)=>!deck.data[offset(x,y)+3]
const sockets=[[180,123],[199,90],[162,97],[104,47],[87,222],[59,214],[67,237]]
const bases=[372,380,388,396,405,413,421]
const capped=v=>Math.max(0,Math.min(255,Math.round(v)))
const bumper=id=>bases.find(g=>g<=id&&id<g+8)
const group=id=>groups.slice(0,id+1).reverse().find(g=>g.name)?.id
function field(id,key){
  let f=groups[id].fields.find(f=>f.type===11&&(key===undefined||f.data.readFloatLE()===key))
  if(f)return Array.from({length:f.data.length/4},(_,i)=>f.data.readFloatLE(i*4))
}
const m=field(3),origin=field(107,700)
// Reference point for an independent check, not a new collision position.
// 600 = circle centre, line midpoint, or mean of non-closing vertices.
// 800 = flipper pivot. The raised platform is at ball Z minus its radius.
function anchor(id){
  const g=group(id),f=field(g,600),pivot=field(g,800)
  if(id<115||(!f&&!pivot))return ['','','']
  let x=0,y=0,z=bumper(id)>=405||(id>=528&&id<=530)?1.06517:0
  if(pivot){x=pivot[1];y=pivot[2]}
  else {
    const n=f[1]>2?f[1]-1:f[1]
    for(let i=0;i<n;i++){x+=f[2+2*i]/n;y+=f[3+2*i]/n}
  }
  const row=i=>m[i]*x+m[i+1]*y+m[i+2]*z+m[i+3]
  return [z,...[0,4].map(i=>(origin[1+i/4]+m[12]*row(i)/row(8)).toFixed(2))]
}
const extra=depths.filter(d=>!images.some(a=>a.id===d.id))
if(String(extra.map(d=>d.id))!=='497,498'||extra.some(d=>d.w!==1||d.h!==1||d.pixels.readUInt16LE()!==0))
  throw Error('Unpaired depth record changed')
const report=[]
for(let a of images){
  let z=depths.find(d=>d.id===a.id),b=img(a).data,hidden=0,visible=0,missing=0,hole=0,match=0
  let x=a.x-table.x,y=a.y-table.y
  let kind=a.id===2?'panel':a.id<107?'digit':a.id===107?'table':a.id<115?'ball':a.id<=260?'light':a.id>=520?'rollover':'hardware'
  let placed=a.id>=115
  let levels=new Set()
  if(z&&(z.w!==a.w||z.h!==a.h||z.stride<a.w))throw Error('bad depth map '+a.id)
  if(a.stride!==Math.ceil(a.w/4)*4)throw Error('bad stride '+a.id)
  for(let j=0;j<a.h;j++)for(let i=0;i<a.w;i++){
    const opaque=b[(j*a.w+i)*4+3]!==0
    if(z){
      let v=z.pixels.readUInt16LE(2*((z.h-1-j)*z.stride+i))
      if(a.id!==107 && (v!==65535)!==opaque)missing++
      if(opaque)levels.add(v)
    }
    if(!opaque){hidden++;continue}
    visible++
    if(placed){
      if(x+i<0||x+i>=table.w||y+j<0||y+j>=table.h)throw Error('outside table '+a.id)
      if(empty(x+i,y+j))hole++
      if(y+j>=416)match++
    }
  }
  const origin=placed?[x,y]:a.id===2?[a.x,a.y]:a.id===107?[0,0]:['','']
  report.push([a.id,groups[group(a.id)]?.name||'',kind,a.x,a.y,...origin,a.w,a.h,hidden,visible,z?[...levels].join('|'):'dynamic/none',missing,hole,match,...anchor(a.id)])
}
if(report.some(r=>r[12]))throw Error('Transparency and depth disagree')
fs.writeFileSync(path.join(dir,'atlas.csv'),'id,name,type,dat_x,dat_y,table_x,table_y,width,height,transparent,covered,z,mask_errors,over_clear_table,clipped_416,anchor_z,projected_x,projected_y\n'+report.map(r=>r.join(',')).join('\n')+'\n')

// Cover only the seven empty mounting recesses. A local shadow follows
// each recess, including frames where the bumper cap changes diameter.
const holes=[]
for(const [sx,sy] of sockets){
  let work=[[sx,sy]],pts=[]
  while(work.length){
    const [x,y]=work.pop()
    if(!empty(x,y))continue
    if(pts.length>240)throw Error('Not a socket')
    deck.data[offset(x,y)+3]=255
    pts.push([x,y]);work.push([x-1,y],[x+1,y],[x,y-1],[x,y+1])
  }
  if(pts.length<120)throw Error('Missing recess')
  holes.push(pts)
}
// Extend the existing plate into the cutouts and remove the offset decorative
// rims. Never fill actual sink holes, the slots, or the outside of the table.
const erase=new Set()
holes.forEach((pts,i)=>{
  for(const [x,y] of pts)for(let j=-3;j<=3;j++)for(let k=-3;k<=3;k++){
    const u=x+k,v=y+j
    if(j*j+k*k>9||empty(u,v))continue
    if(i===0 && v>y && v>=129)continue
    erase.add(offset(u,v))
  }
})
const steps=[-4,4,-4*table.w,4*table.w]
for(let iter=0;iter<160;iter++)for(const k of erase)for(let c=0;c<3;c++)
  deck.data[k+c]=steps.reduce((sum,j)=>sum+deck.data[k+c+j],0)/4
// Restore the blue brushed-metal grain on the raised left platform with
// samples from the same platform. Keep its outer edge and lane slots intact.
for(const k of erase){
  const x=k/4%table.w,y=Math.floor(k/4/table.w)
  if(x>=95||y<201||y>250)continue
  let grain=offset(64+x%10,250+y%10)
  const nearest=Math.min(...[4,5,6].map(i=>Math.hypot(x-sockets[i][0],y-sockets[i][1])))
  const blend=Math.min(.89,Math.max(0,(11-nearest)/3))
  for(let c=0;c<3;c++)deck.data[k+c]=deck.data[k+c]*(1-blend)+plate[grain+c]*blend
}
const mounts=bases.map((base,k)=>{
  const a=images.find(x=>x.id===base),cx=a.x-table.x+a.w/2,cy=a.y-table.y+a.h/2
  const states=images.filter(b=>b.id>=base&&b.id<base+8).map(b=>{
    const pixels=img(b).data
    return holes[k].filter(([x,y])=>{
      const u=x-b.x+table.x,v=y-b.y+table.y
      return u<0||u>=b.w||v<0||v>=b.h||!pixels[4*(u+b.w*v)+3]
    }).length
  })
  const exposedAfter=holes[k].filter(([x,y])=>empty(x,y)).length
  return {base,center:[cx,cy],recess:sockets[k],pixels:holes[k].length,exposedBefore:states,exposedAfter}
})
fs.writeFileSync(path.join(dir,'mounts.json'),JSON.stringify(mounts,null,2))

function scale(a,pixels){
  let c=createCanvas(a.w,a.h),t=createCanvas(a.w*2,a.h*2),g=t.getContext('2d')
  c.getContext('2d').putImageData(pixels,0,0)
  g.imageSmoothingQuality='high'
  g.drawImage(c,0,0,t.width,t.height)
  return g.getImageData(0,0,t.width,t.height).data
}
// The six lane lights and two indicator rings have pinholes in both their
// indexed image and their depth map. Repair only enclosed holes in the
// display cache, then diffuse the light within the original lens boundary.
const lenses=[]
function lens(a,pixels,studio){
  const {w,h,id}=a,p=pixels.data
  const valid=(x,y)=>x>=0&&x<w&&y>=0&&y<h
  const outside=new Uint8Array(w*h),queue=[]
  const point=(x,y)=>{
    if(!valid(x,y))return
    const i=y*w+x
    if(!outside[i]&&!p[i*4+3]){outside[i]=1;queue.push([x,y])}
  }
  for(let x=0;x<w;x++){point(x,0);point(x,h-1)}
  for(let y=0;y<h;y++){point(0,y);point(w-1,y)}
  while(queue.length){
    let [x,y]=queue.pop()
    point(x+1,y);point(x-1,y);point(x,y+1);point(x,y-1)
  }
  let repairs=0,src=p.slice()
  for(let i=0;i<w*h;i++){
    if(outside[i])continue
    if(!src[4*i+3])repairs++
    const x=i%w,y=Math.floor(i/w)
    let weight=0,covered=0,light=0,n=0
    for(let v=-3;v<=3;v++)for(let u=-3;u<=3;u++){
      const k=(y+v)*w+x+u,t=Math.exp(-.31*(u*u+v*v))
      weight+=t
      if(!valid(x+u,y+v)||outside[k])continue
      covered+=t
      if(src[4*k+3]){light+=t*src[4*k+1];n+=t}
    }
    const core=Math.min(1,Math.max(0,(covered/weight-.48)*1.96))
    const l=Math.min(1,light/Math.max(n,1)/85)
    const value=.82*core+.18*l
    p.set([24+74*value,76+129*value,116+131*value,50+195*core],4*i)
  }
  if(!studio)lenses.push({id,repairs})
  return scale(a,pixels)
}
function finish(a,studio){
  const {id,w,h}=a
  if(id===107)return scale(a,deck)
  let pixels=img(a),p=pixels.data,src=p.slice()
  if((id>=255&&id<=260)||(id>=152&&id<=160)||(id>=196&&id<=213))
    return lens(a,pixels,studio)
  const cap=bumper(id),lamp=id>=115&&id<=260,ball=id>=108&&id<=114
  const target=id>=432&&id<=467
  // Masked, robust spatial filter. Never sample the transparent border.
  if(!ball && !(id>=355&&id<=370)){
    for(let i=0;i<w*h;i++){
      const k=i*4
      if(!src[k+3])continue
      let near=[]
      for(let y=Math.max(0,Math.floor(i/w)-1);y<=Math.min(h-1,Math.floor(i/w)+1);y++)
        for(let x=Math.max(0,i%w-1);x<=Math.min(w-1,i%w+1);x++){
          const j=(y*w+x)*4
          if(src[j+3])near.push(j)
        }
      near.sort((a,b)=>src[a+1]-src[b+1])
      const m=near[near.length>>1]
      const outlier=src[k+1]>src[m+1]+68
      const pink=target&&src[k]>src[k+1]+40&&src[k+2]>src[k+1]+40
      for(let c=0;c<3;c++){
        let mean=near.reduce((s,j)=>s+src[j+c],0)/near.length
        p[k+c]=pink?src[k+c]*.8+mean*.2:outlier?src[m+c]*.8+mean*.2:
            .28*src[k+c]+.32*src[m+c]+.4*mean
      }
      if(lamp){
        // A null sprite is OFF in TLight. Normalize dark ON artwork only.
        let lum=p[k+1],glow=Math.min(1,Math.max(0,(lum-4)/54))
        const wide=id===180||id===181||id>=255
        const u=(i%w+.5)*2/w-1,v=(Math.floor(i/w)+.5)*2/h-1
        if(!wide)glow=Math.min(1,.6*glow+.83*Math.max(0,1-u*u-v*v))
        p[k]+=glow*34;p[k+1]+=glow*119;p[k+2]+=glow*135
        p[k+3]=capped(52+glow*217)
      }
    }
  }
  let b=scale(a,pixels)
  // Normalize material highlights in local sprite space. Existing silhouettes,
  // lit states and animation remain sourced from the DAT.
  if(cap||ball)for(let v=0;v<h*2;v++)for(let u=0;u<w*2;u++){
    const k=4*(u+v*w*2),x=(u+.5-w)/w,y=(v+.5-h)/h,r=Math.hypot(x,y)
    if(!b[k+3])continue
    const l=env[Math.max(0,Math.min(63,Math.floor((y+1)*32)))*64+Math.max(0,Math.min(63,Math.floor((x+1)*32)))]
    if(ball){
      if(studio){
        const v=22+.72*l+36*(1-y)+68*Math.exp(-((x+.38)**2+(y+.46)**2)*18)
        b.set([capped(v*.97),capped(v),capped(v*1.05),b[k+3]],k)
      }
      continue
    }
    // Keep the blue lamp inside the original metal ring. Blend away isolated
    // noisy highlights using the circular symmetry of each cap.
    const bevel=Math.exp(-((r-.77)**2)*210),edge=Math.exp(-((r-.91)**2)*410)
    const key=Math.max(0,-x*.53-y*.85)
    const shine=bevel*(78+135*key)+edge*(38+63*(1-key))
    const flash=(id-cap)%2 && r<.7?1:0
    const mix=flash?.72:.38
    const metal=31+40*key+shine+(studio?(l-100)*.32*(r<.72?1:.5):0)
    for(let c=0;c<3;c++)b[k+c]=capped(b[k+c]*mix+(1-mix)*(metal*[.82,1,1.22][c]+[3,9,18][c]))
  }
  return b
}
for(let variant of ['restore','studio']){
  let chunks=[]
  for(const a of images.filter(a=>a.id>=107)){
    let bytes=Buffer.from(finish(a,variant==='studio'))
    for(let i=0;i<bytes.length;i+=4){let tmp=bytes[i];bytes[i]=bytes[i+2];bytes[i+2]=tmp}
    let meta=Buffer.alloc(12);[a.id,2*a.w,2*a.h].forEach((v,i)=>meta.writeInt32LE(v,4*i))
    chunks.push(meta,bytes)
  }
  fs.writeFileSync(path.join(dir,variant+'.pack'),Buffer.concat(chunks))
}
fs.writeFileSync(path.join(dir,'lenses.json'),JSON.stringify(lenses,null,2))
if(process.argv.includes('--for-23')){
  const windows=images.filter(a=>a.id>=139&&a.id<=142).map(a=>Buffer.from(lens(a,img(a),true)))
  fs.writeFileSync(path.join(dir,'windows.rgba'),Buffer.concat(windows))
}
console.log(report.length,'images;',holes.map(h=>h.length),'socket pixels')
