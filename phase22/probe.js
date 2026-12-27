// Bake a monochrome sphere reflection map for small metallic sprites.
// Source: Poly Haven Studio Small 08, 1K HDR, CC0.
const fs=require('fs'),path=require('path'),crypto=require('crypto'),cp=require('child_process')
const root=path.resolve(__dirname,'..'),file=path.join(root,'out22/studio.hdr')
if(!fs.existsSync(file))cp.execFileSync('curl.exe',['-fsSL','https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/studio_small_08_1k.hdr','-o',file])
if(crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')!=='f6a989f89432eb4eee3191364a9c1ceed195c4ec3544173a3c04fd96cb91d0ba')throw Error('HDR source changed')
const data=cp.execFileSync(path.join(root,'build/phase2-ffmpeg.exe'),['-loglevel','error','-i',file,'-vf','scale=512:256,format=rgb24','-f','rawvideo','-'])
const lut=Buffer.alloc(64*64)
for(let i=0;i<lut.length;i++){
  let x=((i%64)+.5)/32-1,y=(Math.floor(i/64)+.5)/32-1,z=Math.sqrt(Math.max(0,1-x*x-y*y))
  let u=(1.68+Math.atan2(2*x*z,2*z*z-1)/(2*Math.PI))%1
  let v=.5+Math.asin(2*y*z)/Math.PI
  let j=(Math.min(255,Math.floor(v*256))*512+Math.floor(u*512))*3
  lut[i]=Math.min(255,(data[j]+2*data[j+1]+data[j+2])/4)
}
fs.writeFileSync(path.join(__dirname,'studio.lut'),lut)
