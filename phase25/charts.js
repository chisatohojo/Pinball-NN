// Standalone numerical charts. All coordinates are in a 1920×1080 edit frame.
const {createCanvas} = require('../phase2/node_modules/@napi-rs/canvas');
const fs=require('fs'), path=require('path');
const dst=process.argv[2];
const palette=['#53e3ce','#ffbf6b','#94aaff','#eb97ca'];
const white='#f0f6fe',dim='#b5c6d9',grid='#2d4054';
const num=n=>n.toLocaleString('en-US');
const csv=p=>{
  const [h,...r]=fs.readFileSync(p,'utf8').trim().split(/\r?\n/).map(v=>v.split(','));
  return r.map(row=>Object.fromEntries(h.map((k,i)=>[k,row[i]])));
};
const dist=require('../phase24/results/summary.json').distribution;
const p1=csv('highlights/generations.csv'),p2=csv('phase2/results/generations.csv');
let c;
function rect(x,y,w,h,col){c.fillStyle=col;c.fillRect(x,y,w,h)}
function text(s,x,y,size=30,col=white,align='left',weight='bold'){
  c.textAlign=align;c.fillStyle=col;c.font=weight+' '+size+'px "Yu Gothic UI", "Yu Gothic"';
  c.fillText(s,x,y);
}
function line(pts,col,w=2){
  c.beginPath();pts.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
  c.strokeStyle=col;c.lineWidth=w;c.lineJoin='round';c.stroke();
}
function start(tag,title,sub){
  rect(0,0,1920,1080,'#08131f');rect(96,77,9,34,palette[0]);
  text('PINBALL–NN    /    '+tag,125,106,30,palette[0]);
  text(title,96,202,66);text(sub,98,263,31,dim);
  rect(96,969,1728,2,grid);
}
function distribution(){
  start('PHASE 2.4','100万試合の得点分布','F2  完全復帰制限    /    CEM 32    /    第89世代・個体1    /    追加学習なし');
  const groups=Array.from({length:11},(_,i)=>dist.slice(i*10,i*10+10).reduce((a,b)=>a+b,0));
  const top=335,bottom=858,span=bottom-top;
  for(let i=0;i<=6;i++){
    const y=bottom-i*span/6;
    line([[224,y],[1816,y]],grid);text(num(10**i),205,y+9,26,dim,'right');
  }
  groups.forEach((v,i)=>{
    const x=302+i*143;
    const h=Math.max(3,Math.log10(v)/6*span);
    rect(x-46,bottom-h,92,h,i===10?palette[1]:palette[0]);
    text(num(v),x,bottom-h-14,29,white,'center');
    text(i===10?'1億以上':i===0?'0～':num(i*1000)+'～',x,909,26,dim,'center');
  });
  text('横軸  得点（万点）   /   1,000万点刻み     •     縦軸  試合数（対数目盛）',96,1030,27,dim);
  text('1億点以上   2 試合',1820,1030,32,palette[1],'right');
}
function trend(two){
  const rows=two?p2:p1, cap=two?7000:2000,step=two?1000:500;
  start(two?'PHASE 2.0':'PHASE 1',two?'完全復帰制限での学習推移':'追加学習100世代の推移',
    (two?'F2  完全復帰制限':'F0  追加制限なし')+'    /    各方式  64個体 × 2 seed × 100世代    /    各試合は最長60分');
  const X=g=>230+(g-1)/99*1550,Y=v=>862-v/cap*465;
  for(let v=0;v<=cap;v+=step){
    line([[230,Y(v)],[1780,Y(v)]],grid);text(num(v),210,Y(v)+9,26,dim,'right');
  }
  for(let g of [1,10,20,30,40,50,60,70,80,90,100])text(g+'',X(g),915,28,dim,'center');
  const names=['CEM 8','CEM 16','CEM 32','GA 8'];
  ['cem8','cem16','cem32','ga8'].forEach((key,i)=>{
    const r=rows.filter(v=>v.method===key&&(!two||v.rule==='F2'));
    if(r.length!==100)throw Error(key);
    const pts=[];
    r.forEach((v,j)=>{
      if(j)pts.push([X(+v.generation),Y(+r[j-1].best/10000)]);
      pts.push([X(+v.generation),Y(+v.best/10000)]);
    });
    line(pts,palette[i],5);
    const x=236+i*398;
    rect(x,325,46,7,palette[i]);text(names[i],x+65,338,30,white);
  });
  text('横軸  世代     •     縦軸  各世代までの最高得点（万点）',96,1030,28,dim);
  text(two?'CEM 32    第89世代で 60,415,250点':'CEM 8    第64世代で 17,993,500点',1820,1030,28,palette[two?2:0],'right');
}
for(const [name,draw] of [['01_distribution',distribution],['02_training_phase1',()=>trend(false)],['03_training_F2',()=>trend(true)]]){
  for(const scale of [1,2]){
    const canvas=createCanvas(1920*scale,1080*scale);c=canvas.getContext('2d');c.scale(scale,scale);
    draw();fs.writeFileSync(path.join(dst,name+(scale===1?'':'_4K')+'.png'),canvas.toBuffer('image/png'));
  }
}
