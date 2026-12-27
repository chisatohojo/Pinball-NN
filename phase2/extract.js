const {createCanvas}=require('@napi-rs/canvas')
const fs=require('fs'),path=require('path')
const {out,images,depths,palette,wav}=require('./dat')
const dir=path.join(out,'atlas')
const rgb=[0,0x800000,0x008000,0x808000,0x80,0x800080,0x8080,0xc0c0c0,0xc0dcc0,0xa6caf0]
const name=n=>String(n).padStart(3,'0')
function decode(a,depth=false){
  const c=createCanvas(a.w,a.h),g=c.getContext('2d'),im=g.createImageData(a.w,a.h)
  if(a.flags&4 || !Number.isInteger(a.stride))throw Error('Unsupported bitmap')
  for(let i=0;i<a.w*a.h;i++){
    const p=(a.h-1-Math.floor(i/a.w))*a.stride+i%a.w
    const b=depth?a.pixels.readUInt16LE(2*p):a.pixels[p]
    const v=depth?((b>>8)*0x10101):b<10?rgb[b]:b===255?0xffffff:palette.readUInt32LE(4*b)
    im.data.set([v>>16&255,v>>8&255,v&255,depth||b?255:0],i*4)
  }
  g.putImageData(im,0,0)
  return c
}
function sheet(list,get,title,file,cols=12){
  const w=144,h=110,n=Math.ceil(list.length/cols),c=createCanvas(w*cols,h*n+78),g=c.getContext('2d')
  g.fillStyle='#090e19';g.fillRect(0,0,c.width,c.height)
  g.fillStyle='#4de0ee';g.font='bold 24px "Segoe UI"';g.fillText(title,22,46)
  list.forEach((a,i)=>{
    const x=i%cols*w,y=78+Math.floor(i/cols)*h
    g.fillStyle='#152335';g.fillRect(x+2,y+2,w-4,h-4)
    const s=get(a),z=Math.min((w-14)/s.width,(h-34)/s.height)
    g.imageSmoothingEnabled=false
    g.drawImage(s,x+(w-s.width*z)/2,y+(h-24-s.height*z)/2,s.width*z,s.height*z)
    g.fillStyle='#cdf1fc';g.font='13px Consolas';g.fillText(name(a.id)+' '+(a.name||a.w+' x '+a.h),x+8,y+h-10)
  })
  fs.writeFileSync(path.join(dir,file+'.png'),c.toBuffer('image/png'))
}
function extract(){
  fs.mkdirSync(dir,{recursive:true})
  const meta=[]
  for(const [type,list] of [['color',images],['depth',depths]]){
    const depth=type==='depth'
    fs.mkdirSync(path.join(dir,type),{recursive:true})
    for(const a of list){
      const c=decode(a,depth)
      const dst=path.join(dir,type,name(a.id))
      fs.writeFileSync(dst+'.png',c.toBuffer('image/png'))
      if(depth)fs.writeFileSync(dst+'.u16',a.pixels)
      const {pixels,...record}=a
      meta.push({type,...record})
    }
    sheet(list,a=>decode(a,depth),'OPEN CADET    /    '+type.toUpperCase()+'    /    '+list.length+'    /    DAT GROUP ID',type)
  }
  fs.writeFileSync(path.join(dir,'index.json'),JSON.stringify({meta,wav},null,2))
  sheet(images.filter(a=>[5,6,7,8,9,10,11,12,13,14,108,114,180,355,372,373,380,405,432,435,447,473,480,481].includes(a.id)),decode,'OPEN CADET    /    ORIGINAL','inspect',6)
}
if(require.main===module)extract()
module.exports={decode,sheet,dir,name}
