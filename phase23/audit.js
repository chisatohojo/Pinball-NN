// Static DAT -> engine object -> collision group -> presentation crosswalk.
const fs=require('fs'),path=require('path')
const {parts,edges,csv,out,base,unique,components,images,observations,project,radius,deck,
    outline,field,surface,trigger,dist,groups,planes,mean}=require('./mesh')
const report=path.join(__dirname,'results')
const layout=JSON.parse(fs.readFileSync(path.join(out,'registration.json')))
const fix=new Map(layout.corrections.map(c=>[c.id,c]))
const stats=csv('positions',path.join(out,'corrected'))
const atlas=csv('atlas',out)
const names=new Map(parts.filter(p=>p.bitmap!=='').map(p=>[p.bitmap,p]))
const groupsOf=id=>groups.filter(g=>g.id>=261&&g.id<=279&&g.fields.some(f=>{
  if(f.type!==10||f.data.readInt16LE()!==1027)return false
  for(let i=2;i<f.data.length;i+=2)if(f.data.readInt16LE(i)===id)return true
  return false
})).map(g=>g.name).join('|')
function csvOut(name,rows){
  const keys=Object.keys(rows[0])
  const buf=[keys.join(','),...rows.map(row=>keys.map(k=>{
    let val=row[k]??''
    if(typeof val==='number'&&!Number.isInteger(val))val=val.toFixed(5)
    return String(val).includes(',')?'"'+val+'"':val
  }).join(','))]
  fs.writeFileSync(path.join(report,name+'.csv'),buf.join('\n')+'\n')
}
function bounds(e){
  let ps=outline(e),xs=ps.map(p=>p[0]),ys=ps.map(p=>p[1])
  if(![...xs,...ys].every(Number.isFinite))throw Error('nonfinite projection')
  return {xmin:Math.min(...xs),xmax:Math.max(...xs),ymin:Math.min(...ys),ymax:Math.max(...ys)}
}
function inside([x,y],corners){
  const sides=corners.map(([a,b],i)=>{
    const [c,d]=corners[(i+1)%corners.length]
    return (x-a)*(d-b)-(y-b)*(c-a)
  })
  return sides.every(v=>v>=0)||sides.every(v=>v<=0)
}
function inspect(){
  const shapes=edges.map(e=>({...e,...bounds(e)}))
  csvOut('collision',shapes)
  for(const name of ['parts','planes'])fs.copyFileSync(path.join(base,name+'.csv'),path.join(report,name+'.csv'))
  const aligned=fs.readFileSync(path.join(out,'aligned.pack'))
  const pixels=new Map()
  for(let n=730*940;n<aligned.length;){
    let [id,w,h,x,y]=[0,4,8,12,16].map(v=>aligned.readInt32LE(n+v))
    n+=20
    pixels.set(id,{w,h,x,y,data:aligned.subarray(n,n+4*w*h)})
    n+=4*w*h
  }
  const ledger=atlas.map(a=>{
    const p=names.get(a.id),im=pixels.get(a.id),m=stats.find(t=>t.id===a.id)
    const adjustment=fix.get(a.id)
    const fixed=a.id>=115
    const sourceId=p?.id
    if(fixed&&(!p||p.x!==a.table_x||p.y!==a.table_y||m&&(m.wrong_position||m.wrong_size||m.wrong_depth)))
      throw Error('DAT placement '+a.id)
    if(a.mask_errors||im&&(im.w!==2*a.width||im.h!==2*a.height))throw Error('invalid bitmap '+a.id)
    const x=fixed?p.x+im.x/2:null,y=fixed?p.y+im.y/2:null
    let count=0,sx=0,sy=0,exposed=0,spill=0
    const aperture=layout.windows[a.id-139]
    if(fixed){
      const bg=pixels.get(107).data
      for(let j=0;j<im.h;j++)for(let i=0;i<im.w;i++){
        const alpha=im.data[(j*im.w+i)*4+3]
        if(!alpha)continue
        const u=2*x+i,v=2*y+j
        if(u<0||u>=730||v<0||v>=940)throw Error('outside '+a.id)
        if(!bg[4*(v*730+u)+3])exposed++
        if(aperture&&alpha>=128&&!inside([(u+.5)/2,(v+.5)/2],aperture))spill++
        count+=alpha;sx+=alpha*(u+.5)/2;sy+=alpha*(v+.5)/2
      }
      if(!count)throw Error('empty '+a.id)
    }
    let ref=sourceId,relation='direct'
    if(a.id>=255&&a.id<=260){ref=a.id+276;relation='fuel-trigger'}
    else if(a.id>=214&&a.id<=216){ref=a.id+314;relation='roll-indicator'}
    else if(a.id>=139&&a.id<=142){ref=null;relation='window'}
    else if(a.type==='light'){ref=null;relation='indicator'}
    else if(!fixed){ref=null;relation=a.type==='ball'?'moving':'screen'}
    const obj=ref==null?[]:shapes.filter(e=>e.id===ref)
    if(fixed&&relation==='direct'&&!obj.length)throw Error('no grid entry '+a.id)
    let point,z,refXY
    if(obj.length){
      let e=obj[0]
      if(e.type==='circle'&&obj.length===1)point=[e.x,e.y]
      else if(ref===355||ref===363)point=field(ref,800).slice(1,3)
      else if(ref>=528&&ref<=536)point=trigger(ref).world
      else {
        const dat=field(ref,600)
        if(dat){
          const n=dat[1]>2?dat[1]-1:dat[1]
          point=mean(Array.from({length:n},(_,i)=>[dat[i*2+2],dat[i*2+3]]))
        }
      }
      if(point){
        z=surface(e,...point)
        refXY=project(...point,z)
      }
    }
    const goal=adjustment?.goal
    const post=count?[sx/count,sy/count]:null
    if(adjustment&&dist(adjustment.after,post)>1e-6)throw Error('render mismatch '+a.id)
    return {id:a.id,name:a.name,type:a.type,component:sourceId,group:groupsOf(a.id),relation,
      collider:obj.length?ref:'',mask:[...new Set(obj.map(e=>e.mask))].join('|'),segments:obj.length,
      dat_x:a.dat_x,dat_y:a.dat_y,table_x:a.table_x,table_y:a.table_y,width:a.width,height:a.height,
      alpha_zero:a.transparent,z_map:a.z,alpha_z_errors:a.mask_errors,over_clear_before:a.over_clear_table,
      x,y,clear_samples_2x:fixed?exposed:'',outside_window_2x:aperture?spill:'',center_x:post?.[0],center_y:post?.[1],
      world_x:point?.[0],world_y:point?.[1],surface_z:z,projected_x:refXY?.[0],projected_y:refXY?.[1],
      placement:adjustment?.kind??(fixed?'as-authored':relation),
      target_x:goal?.[0],target_y:goal?.[1],old_distance:goal?dist(adjustment.before,goal):'',
      new_distance:goal?dist(post,goal):'',frames:m?.frames??0}
  })
  csvOut('objects',ledger)
  const totals={images:ledger.length,engineComponents:components,engineStates:parts.length,registeredEdges:unique,
    segments:edges.length,planes:planes.length,observedImages:stats.length,
    observations:stats.reduce((s,t)=>s+t.frames,0),ball:observations,ballRadius:radius,upperLevel:deck,
    depthMaskErrors:ledger.reduce((s,a)=>s+a.alpha_z_errors,0),adjustedStates:fix.size,
    byType:{},minJacobian:layout.minDet,tableOrigin:[137,2],camera:field(3),principalPoint:field(107,700).slice(1)}
  for(const kind of new Set(layout.corrections.map(c=>c.kind))){
    const rows=ledger.filter(t=>t.placement===kind)
    totals.byType[kind]={states:rows.length,beforeMax:Math.max(...rows.map(r=>r.old_distance)),
        afterMax:Math.max(...rows.map(r=>r.new_distance))}
  }
  if(ledger.length!==images.length||ledger.length!==318||names.size!==306)throw Error('incomplete')
  fs.writeFileSync(path.join(report,'audit.json'),JSON.stringify(totals,null,2)+'\n')
  fs.copyFileSync(path.join(out,'registration.json'),path.join(report,'registration.json'))
  console.log(totals.byType)
}
module.exports={inspect,report,layout,fix}
if(require.main===module){fs.mkdirSync(report,{recursive:true});inspect()}
