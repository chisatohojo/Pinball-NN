// Projection and inspection of the engine's constructed grid. World space
// uses the table's XY axes, and a separate Z value for the rolling surface.
const fs=require('fs'),path=require('path')
const {root,groups,images}=require('../phase2/dat')
const out=path.join(root,'out23'),base=path.join(out,'base')
function csv(name,dir=base){
  const [head,...data]=fs.readFileSync(path.join(dir,name+'.csv'),'utf8').trim().split(/\r?\n/)
  const keys=head.split(',')
  return data.map(line=>{
    const cells=line.split(',')
    if(cells.length!==keys.length)throw Error('bad '+name+' row '+line)
    return Object.fromEntries(keys.map((k,i)=>[k,cells[i]!==''&&Number.isFinite(+cells[i])?+cells[i]:cells[i]]))
  })
}
const parts=csv('parts'),edges=csv('edges'),planes=csv('planes')
const [radius,unique,components]=fs.readFileSync(path.join(base,'grid.txt'),'utf8').trim().split(' ').map(Number)
function field(id,tag){
  const f=groups[id].fields.find(v=>v.type===11&&(tag===undefined||v.data.readFloatLE()===tag))
  if(f)return Array.from({length:f.data.length/4},(_,i)=>f.data.readFloatLE(4*i))
}
const m=field(3),center=field(107,700)
function project(x,y,z){
  const v=i=>m[i]*x+m[i+1]*y+m[i+2]*z+m[i+3]
  const s=m[12]/v(8)
  return [center[1]+v(0)*s,center[2]+v(4)*s]
}
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
const add=(p,q)=>p.map((a,i)=>a+q[i])
const sub=(p,q)=>p.map((a,i)=>a-q[i])
const mean=pts=>pts.reduce(add,[0,0]).map(x=>x/pts.length)
const zLevel=(p,x,y)=>p.a*x+p.b*y+p.c
const pl=p=>[[p.x1,p.y1],[p.x2,p.y2],[p.x3,p.y3]]
const ramp=planes.filter(p=>p.id===101)
function nearestPlane(x,y){
  let best=Infinity,active
  for(const p of ramp){
    const vs=pl(p)
    const cross=vs.map(([u,v],i)=>{
      const [a,b]=vs[(i+1)%3]
      return (x-u)*(b-v)-(y-v)*(a-u)
    })
    if(cross.every(t=>t>=-1e-5)||cross.every(t=>t<=1e-5))return p
    const d=Math.min(...vs.map(q=>dist(q,[x,y])))
    if(d<best){best=d;active=p}
  }
  return active
}
function measure(){
  const zs=[],counts={},seen={}
  let differences=0
  for(const line of fs.readFileSync(path.join(base,'balls.csv'),'utf8').trim().split(/\r?\n/).slice(1)){
    const [,id,x,y,,wx,wy,wz,mask]=line.split(',').map(Number)
    counts[mask]=(counts[mask]||0)+1
    if(mask===4&&wz>1.3)zs.push(wz-radius)
    const [u,v]=project(wx,wy,wz)
    const half=Math.floor(images.find(b=>b.id===id).w/2)
    if(Math.abs(u-x-half-0.5)>.501||Math.abs(v-y-half-0.5)>.501)differences++
    seen[id]=(seen[id]||0)+1
  }
  zs.sort((a,b)=>a-b)
  if(!zs.length)throw Error('Missing upper track samples')
  return {deck:zs[Math.floor(zs.length/2)],upperSamples:zs.length,counts,differences,seen}
}
const observations=measure(),deck=observations.deck
function surface(e,x,y){
  if(e.plane>=0)return zLevel(planes.find(p=>p.id===e.id&&p.plane===e.plane),x,y)
  if(e.mask===4)return deck
  if(e.mask===2||e.mask===6){
    if(e.id===105)return -5
    return Math.max(0,Math.min(deck,zLevel(nearestPlane(x,y),x,y)))
  }
  return 0
}
function points(e,n=48){
  if(e.type==='line')return [[e.x,e.y],[e.u,e.v]]
  return Array.from({length:n+1},(_,i)=>{
    let a=i*2*Math.PI/n
    return [e.x+Math.cos(a)*e.r,e.y+Math.sin(a)*e.r]
  })
}
function outline(e){
  return points(e).map(([x,y])=>project(x,y,surface(e,x,y)+radius))
}
function trigger(id){
  // Rollover "600" and "603" are the opposite directions of the same edge.
  const region=edges.filter(e=>e.id===id&&e.enabled)
  if(region.length!==4)throw Error('sensor '+id)
  const world=mean(region.map(e=>[e.x,e.y]))
  return {world,z:surface(region[0],...world),edges:region}
}
module.exports={root,groups,images,out,base,csv,edges,planes,parts,field,project,dist,add,sub,mean,
  radius,unique,components,observations,deck,pl,zLevel,surface,outline,trigger}
