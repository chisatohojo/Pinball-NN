const {createCanvas,ImageData}=require('../phase2/node_modules/@napi-rs/canvas')
const {images,edges,outline,project,radius,surface}=require('./mesh')
const {decode}=require('../phase2/extract')
const fs=require('fs')
function frame(file){
  const bytes=fs.readFileSync(file)
  if(bytes.length!==1200*940*4)throw Error(file)
  for(let i=0;i<bytes.length;i+=4){
    const b=bytes[i];bytes[i]=bytes[i+2];bytes[i+2]=b;bytes[i+3]=255
  }
  const c=createCanvas(1200,940)
  c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(bytes),1200,940),0,0)
  return c
}
function line(g,pts,color,width=.4,dash=[]){
  g.save();g.lineWidth=width;g.strokeStyle=color;g.setLineDash(dash)
  g.beginPath()
  for(let i=0;i<pts.length;i++)i?g.lineTo(...pts[i]):g.moveTo(...pts[i])
  g.stroke();g.restore()
}
function ring(g,xy,r,color,width=.45){
  g.beginPath();g.strokeStyle=color;g.lineWidth=width
  g.arc(...xy,r,0,Math.PI*2);g.stroke()
}
function drawEdges(g,where=()=>true){
  for(const e of edges){
    if(!where(e)||e.id===100)continue
    const sensor=e.id>=520&&e.id<=537,ramp=e.plane>=0
    if(sensor&&!e.enabled)continue
    const color=sensor?'#79ffa6':ramp?'#ffbe6277':e.mask===1?'#67dcffb0':'#ffb55aeb'
    line(g,outline(e),color,ramp?.27:sensor?.45:.36)
    if(e.id>=372&&e.id<=421)ring(g,project(e.x,e.y,surface(e,e.x,e.y)+radius),.7,color)
  }
}
function region(source,bounds,s=4){
  const [x,y,w,h]=bounds
  const c=createCanvas(w*s,h*s),g=c.getContext('2d')
  g.fillStyle='#030811';g.fillRect(0,0,c.width,c.height)
  g.scale(s,s);g.translate(-x,-y)
  g.drawImage(source,0,0,source.width===365?365:600,470)
  return [c,g]
}
const board=()=>decode(images.find(a=>a.id===107))
function png(c,file){fs.writeFileSync(file,c.toBuffer('image/png'))}
module.exports={frame,region,board,png,line,ring,drawEdges}
