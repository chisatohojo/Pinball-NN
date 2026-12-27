// Read the CC0 PARTOUT resource directly. Type 12 fields are depth buffers.
const fs=require('fs'),path=require('path')
const root=path.resolve(__dirname,'..'),out=path.join(root,'out2')
const file=fs.readFileSync(path.join(root,'data','PINBALL.DAT'))
const groups=[], images=[], depths=[], wav={}
let palette, offset=183+file.readUInt16LE(181)
for(let id=0;id<file.readUInt16LE(175);++id){
  let count=file[offset++],name='',fields=[]
  while(count--){
    let type=file[offset++],length=[0,2].includes(type)?2:type===13?0:file.readUInt32LE(offset)
    if(![0,2,13].includes(type))offset+=4
    const data=file.subarray(offset,offset+=length)
    if(type===3)name=data.toString('ascii').split('\0')[0]
    if(type===5)palette=data
    if(type===9 && /\.wav/i.test(data.toString()))wav[id]=data.toString().split('\0')[0]
    fields.push({type,data})
  }
  groups.push({id,name,fields})
  for(const {type,data} of fields){
    if(type===1){
      const [w,h,x,y]=[1,3,5,7].map(i=>data.readInt16LE(i))
      images.push({id,name,w,h,x,y,flags:data[13],stride:(data.length-14)/h,pixels:data.subarray(14)})
    }
    if(type===12)depths.push({id,name,w:data.readInt16LE(0),h:data.readInt16LE(2),stride:data.readInt16LE(4),pixels:data.subarray(14)})
  }
}
if(offset!==file.length)throw Error('unexpected DAT length')
module.exports={root,out,groups,images,depths,palette,wav}
if(require.main===module){
  console.log(groups.length,images.length,depths.length,palette.length,wav)
  console.log(images.map(o=>o.id+' '+o.name+' '+o.w+'x'+o.h+' @'+o.x+','+o.y+' '+o.flags).join('\n'))
}
