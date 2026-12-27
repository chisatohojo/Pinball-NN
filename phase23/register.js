// Inverse, compactly supported radial basis registration of the Open Cadet
// plate. Inputs and outputs are in the 365 x 470 DAT image's pixel space.
const fs=require('fs'),path=require('path')
const {decode}=require('../phase2/extract')
const {out,edges,project,mean,sub,add,dist,trigger,radius,deck,images,parts}=require('./mesh')
const W=730,H=940
const bytes=fs.readFileSync(path.join(out,'restore.pack'))
const sprites=new Map()
const own=new Map(parts.filter(p=>p.bitmap!=='').map(p=>[p.bitmap,p]))
for(let i=0;i<bytes.length;){
  const [id,w,h]=[0,4,8].map(k=>bytes.readInt32LE(i+k));i+=12
  const p=own.get(id)
  const pix=bytes.subarray(i,i+4*w*h)
  sprites.set(id,{id,w,h,pix,x:p?.x??0,y:p?.y??0,dx:0,dy:0})
  i+=pix.length
}
const pins=[],corrections=[],cups=[]
function pin(label,from,to){pins.push({label,from,to})}
const srcTable=images.find(a=>a.id===107)
const plate=decode(srcTable).getContext('2d').getImageData(0,0,365,470).data
function hole(seed){
  const todo=[seed],visited=new Set(),points=[]
  while(todo.length){
    let [x,y]=todo.pop(),k=x+y*365
    if(plate[4*k+3]||visited.has(k))continue
    visited.add(k);points.push([x+.5,y+.5])
    if(points.length>240)throw Error('Non-socket')
    todo.push([x-1,y],[x+1,y],[x,y-1],[x,y+1])
  }
  if(points.length<100)throw Error('Socket missing')
  return {center:mean(points),points}
}
const seats=[[405,87,222],[413,59,214],[421,67,237]]
for(const [id,x,y] of seats){
  const e=edges.find(e=>e.id===id&&e.type==='circle')
  const {center:old,points}=hole([x,y]),foot=project(e.x,e.y,deck),contact=project(e.x,e.y,deck+radius)
  pin('cup-'+id,old,foot)
  // Centre-only interpolation stretches the recess closest to the rail.
  // Bind the existing machined rim rigidly, not just its centre.
  for(let i=0;i<8;i++){
    const a=i*Math.PI/4,d=[8.5*Math.cos(a),8*Math.sin(a)]
    pin('rim-'+id,add(old,d),add(foot,d))
  }
  cups.push({id,old,foot,contact,r:e.r,pixels:points.length})
}
// The three slots on the same deck must follow the rollovers as the lower
// end of the metal plate moves. These landmarks are measured on table 107.
const slots=[[59.6,185],[70,188.4],[89.5,195.5]]
for(let i=0;i<3;i++){
  const t=trigger(528+i)
  const seat=add(project(...t.world,t.z),[.5,-4.2])
  pin('roll-'+(528+i),slots[i],seat)
  for(const sign of [-1,1]){
    const v=[-1.35*sign,9.4*sign]
    pin('slot-end-'+(528+i),add(slots[i],v),add(seat,v))
  }
}
// Fuel lamps have their own trigger polygons on the lower path. Move the
// painted channel to that line, keeping the upper bridge BETWEEN the last
// two sensors. The seam beside the flippers and the board edge stay fixed.
const fuel=[[117.3,197],[109.1,183.5],[100.1,170.8],[93,157.5],[82.4,146],[77.4,130.9]]
for(let i=0;i<6;i++){
  const t=trigger(531+i)
  pin('fuel-'+(255+i),fuel[i],project(...t.world,t.z))
}
for(const [x,y] of [[36,262],[29,244],[27,226],[31,202],[40,182],[50,157],[54,131],
  [73,108],[106,122],[121,141],[143,165],[145,200],[110,227],[103,249],[77,277]]){
  pin('fixed',[x,y],[x,y])
}
function solve(){
  // Wendland C2 kernel. Solve once, sample the inverse map at pixel centres.
  const support=45
  function phi(a,b,x,y){
    let q=Math.sqrt((x-a)**2+(y-b)**2)/support
    return q>=1?0:(1-q)**4*(1+4*q)
  }
  let matrix=pins.map(p=>[...pins.map(q=>phi(...p.to,...q.to)),...sub(p.from,p.to)])
  for(let i=0;i<pins.length;i++){
    let row=matrix[i],pivot=row[i]
    if(Math.abs(pivot)<1e-8)throw Error('Singular landmarks')
    for(let k=i;k<row.length;k++)row[k]/=pivot
    for(let j=0;j<matrix.length;j++){
      if(i===j)continue
      const a=matrix[j][i]
      for(let k=i;k<row.length;k++)matrix[j][k]-=a*row[k]
    }
  }
  const coeff=pins.map((p,i)=>[...p.to,...matrix[i].slice(-2)])
  return (x,y)=>{
    let u=x,v=y
    for(const [a,b,du,dv] of coeff){
      let f=phi(a,b,x,y)
      u+=du*f;v+=dv*f
    }
    // Do not move the cabinet side wall with the raised playfield.
    const f=Math.max(0,Math.min(1,(x-(74-.16*y))/7))
    const k=f*f*(3-2*f)
    return [x+k*(u-x),y+k*(v-y)]
  }
}
const warp=solve()
const mapped=pins.map(p=>({...p,residual:dist(warp(...p.to),p.from)}))
// Bilinear in premultiplied colour to avoid dark fringes.
function sample(buf,w,h,x,y,dst,k,rgba=false){
  let X=Math.floor(x),Y=Math.floor(y),dx=x-X,dy=y-Y
  let a=0,b=0,g=0,r=0
  for(let j=0;j<2;j++)for(let i=0;i<2;i++){
    if(X+i<0||Y+j<0||X+i>=w||Y+j>=h)continue
    let n=4*((Y+j)*w+X+i),t=buf[n+3]*(i?dx:1-dx)*(j?dy:1-dy)
    a+=t;b+=t*buf[n];g+=t*buf[n+1];r+=t*buf[n+2]
  }
  if(a>0){
    dst[k]=Math.round((rgba?r:b)/a);dst[k+1]=Math.round(g/a)
    dst[k+2]=Math.round((rgba?b:r)/a);dst[k+3]=Math.round(a)
  }
}
const cover=Buffer.alloc(W*H)
function under(x,y){
  const rows=[[129,77,99],[136,64,111],[143,59,86],[151,57,77],[166,56,78],[181,53,97],
    [209,48,96],[233,46,94],[242,49,93],[250,60,86],[259,62,81],[278,61,79],[284,67,73]]
  if(y<129||y>=284||x<46||x>111)return false
  for(let i=1;i<rows.length;i++){
    const [a,l,r]=rows[i-1],[b,L,R]=rows[i]
    if(y<=b)return x>=l+(L-l)*(y-a)/(b-a)&&x<=r+(R-r)*(y-a)/(b-a)
  }
  return false
}
const table=sprites.get(107)
const aligned=Buffer.from(table.pix)
let minDet=Infinity
for(let j=120;j<650;j++)for(let i=0;i<382;i++){
  const x=(i+.5)/2,y=(j+.5)/2
  const [u,v]=warp(x,y),k=j*W+i
  const [a,b]=sub(warp(x+.5,y),[u,v]),[c,d]=sub(warp(x,y+.5),[u,v])
  minDet=Math.min(minDet,4*(a*d-b*c))
  cover[k]=Number(under(u,v))
  if(Math.abs(x-u)+Math.abs(y-v)<1e-6&&!cups.some(p=>dist([x,y],p.foot)<14))continue
  if(cups.some(p=>dist([u,v],p.old)<14)){
    // Restore the actual machined rim and socket from 107, including its
    // original transparency. The cap and its short side wall cover the bore.
    aligned.fill(0,k*4,k*4+4)
    sample(plate,365,470,u-.5,v-.5,aligned,k*4,true)
    aligned[k*4+3]=255
  }else sample(table.pix,W,H,u*2-.5,v*2-.5,aligned,k*4)
}
if(minDet<=0)throw Error('Registration folded '+minDet)
table.pix=aligned

function centroid(p){
  let x=0,y=0,t=0
  for(let j=0;j<p.h;j++)for(let i=0;i<p.w;i++){
    const a=p.pix[4*(i+j*p.w)+3]
    x+=(i+.5)*a;y+=(j+.5)*a;t+=a
  }
  return [p.x+(p.dx+x/t)/2,p.y+(p.dy+y/t)/2]
}
function place(p,goal,kind){
  const before=centroid(p)
  const [dx,dy]=sub(goal,before)
  p.dx=Math.round(2*dx);p.dy=Math.round(2*dy)
  corrections.push({id:p.id,kind,before,goal,after:centroid(p)})
}
for(const cup of cups){
  for(let i=0;i<8;i++)place(sprites.get(cup.id+i),cup.contact,'bumper')
  // Reuse the existing metal skirt sampled down the projection axis. A
  // shifted cap alone would reveal black pieces of the hole at steep angles.
  const p=sprites.get(cup.id)
  for(let s=1;s>=0;s-=.2){
    let pos=add(cup.contact,sub(cup.foot,cup.contact).map(x=>x*s))
    let [x0,y0]=pos.map(a=>Math.round(2*a))
    for(let j=0;j<p.h;j++)for(let i=0;i<p.w;i++){
      let from=4*(j*p.w+i),x=x0+i-Math.floor(p.w/2),y=y0+j-Math.floor(p.h/2)
      let to=4*(y*W+x),a=p.pix[from+3]/255
      a*=Math.max(0,Math.min(1,(18.8-Math.hypot(x-x0,y-y0))/1.8))
      for(let c=0;c<3;c++)aligned[to+c]=Math.round(aligned[to+c]*(1-a)+p.pix[from+c]*.5*a)
    }
  }
}
for(let i=0;i<3;i++){
  const t=trigger(528+i),pt=project(...t.world,t.z)
  const p=sprites.get(528+i)
  place(p,pt,'rollover')
  // A metal switch occupies the lower half of the narrow channel. Soften
  // rectangular cutout corners without moving the roller's centre.
  for(let j=0;j<p.h;j++)for(let k=0;k<p.w;k++){
    const u=(k+.5)/p.w,v=(j+.5)/p.h
    const t=4*(p.w*j+k)
    const f=Math.min(1,Math.min(u,1-u,v,1-v)*4.5)
    p.pix[t+3]=Math.round(p.pix[t+3]*f)
  }
  const [dx,dy]=sub(pt,centroid(p))
  p.dx+=Math.round(2*dx);p.dy+=Math.round(2*dy)
  // The indicator belongs above the switch, along the sloping slot.
  place(sprites.get(214+i),add(pt,[1.1,-8.4]),'indicator')
}
const windows=[
  [[253,100],[267,100],[267,114],[252,110]],
  [[248,83],[262,79],[267,92],[252,92]],
  [[238,68],[249,61],[258,72],[245,76]],
  [[218,51],[225,45],[242,55],[233,62]]
]
// Reorient the actual alpha silhouette by its principal axis. Limit the
// illuminated parts to the clear width between side rails.
function fitLamp(p,goal,angle,width,height,kind){
  const before=centroid(p),[x0,y0]=sub(before,[p.x,p.y]).map(u=>u*2)
  let A=0,B=0,C=0
  for(let j=0;j<p.h;j++)for(let i=0;i<p.w;i++){
    const x=i+.5-x0,y=j+.5-y0,a=p.pix[4*(j*p.w+i)+3]
    A+=x*x*a;B+=x*y*a;C+=y*y*a
  }
  const theta=Math.atan2(2*B,A-C)/2,src=Buffer.from(p.pix)
  let co=Math.cos(theta),si=Math.sin(theta),U=0,V=0
  for(let j=0;j<p.h;j++)for(let i=0;i<p.w;i++){
    let k=4*(p.w*j+i),x=i+.5-x0,y=j+.5-y0
    if(src[k+3]<45)continue
    U=Math.max(U,Math.abs(co*x+si*y))
    V=Math.max(V,Math.abs(co*y-si*x))
  }
  p.dx=Math.round(2*(goal[0]-p.x)-p.w/2)
  p.dy=Math.round(2*(goal[1]-p.y)-p.h/2)
  const ox=2*(goal[0]-p.x)-p.dx,oy=2*(goal[1]-p.y)-p.dy
  const cx=Math.cos(angle),sy=Math.sin(angle)
  p.pix=Buffer.alloc(src.length)
  for(let j=0;j<p.h;j++)for(let i=0;i<p.w;i++){
    const x=i+.5-ox,y=j+.5-oy
    const u=(cx*x+sy*y)*U/width,v=(cx*y-sy*x)*V/height
    sample(src,p.w,p.h,x0+co*u-si*v-.5,y0+si*u+co*v-.5,p.pix,4*(j*p.w+i))
  }
  corrections.push({id:p.id,kind,before,goal,after:centroid(p)})
}
for(let i=0;i<6;i++){
  const t=trigger(531+i),id=255+i
  const z=i===5?.25:0
  const goal=project(...t.world,z)
  const slope=t.edges.map(e=>[e.u-e.x,e.v-e.y,e]).sort((a,b)=>Math.hypot(...b.slice(0,2))-Math.hypot(...a.slice(0,2)))[0][2]
  const [x,y]=sub(project(slope.u,slope.v,z),project(slope.x,slope.y,z))
  fitLamp(sprites.get(id),goal,Math.atan(y/x),[13.2,11.5,10.4,10,9.4,10][i],i<4?6:4.5,'fuel')
}
const lenses=fs.readFileSync(path.join(out,'windows.rgba'))
let offset=0
for(let i=0;i<4;i++){
  const p=sprites.get(139+i),corners=windows[i]
  const original=centroid(p)
  p.pix=Buffer.from(lenses.subarray(offset,offset+p.pix.length))
  offset+=p.pix.length
  for(let j=0;j<p.pix.length;j+=4){
    const t=p.pix[j];p.pix[j]=p.pix[j+2];p.pix[j+2]=t
  }
  const goal=mean(corners)
  fitLamp(p,goal,[.12,-.12,-.43,-.71][i],[13.6,12.5,12,10.6][i],[6,5,5.5,5][i],'hyperspace')
  corrections.at(-1).before=original
}
const buffers=[cover]
for(const correction of corrections)correction.after=centroid(sprites.get(correction.id))
for(const p of sprites.values()){
  const meta=Buffer.alloc(20)
  ;[p.id,p.w,p.h,p.dx,p.dy].forEach((v,i)=>meta.writeInt32LE(v,4*i))
  buffers.push(meta,p.pix)
}
fs.writeFileSync(path.join(out,'aligned.pack'),Buffer.concat(buffers))
fs.writeFileSync(path.join(out,'registration.json'),JSON.stringify({cups,windows,pins:mapped,minDet,corrections},null,2))
console.log('registered',corrections.length,'states, minimum determinant',minDet)
