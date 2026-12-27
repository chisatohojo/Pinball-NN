// Draw directly from the two native frame buffers, never from a screenshot.
const {createCanvas}=require('../phase2/node_modules/@napi-rs/canvas')
const {frame,region,png,line,ring,drawEdges,board}=require('./plot')
const {out,edges,outline,trigger,project,add,sub,radius}=require('./mesh')
const {inspect,report,layout,fix}=require('./audit')
const path=require('path'),fs=require('fs')
const blue='#62D4FF',mint='#81FFB7',coral='#FF847A',amber='#FFC367',paper='#EDF3FB',muted='#AFC1D8'
const boxes=[[16,166,112,106],[43,106,112,106],[194,25,112,106]]
const headings=['左下のバンパーと台座','左の坂と燃料ランプ','右上のカーブとランプ']
function surface(w,h){
  const c=createCanvas(w,h),g=c.getContext('2d')
  g.fillStyle='#0A121D';g.fillRect(0,0,w,h)
  return [c,g]
}
function text(g,x,y,str,size=18,color=paper,bold=false){
  g.fillStyle=color;g.font=(bold?'bold ':'')+size+'px "Yu Gothic UI", "Meiryo", sans-serif'
  g.fillText(str,x,y)
}
function poly(g,pts,color,width=.36){line(g,[...pts,pts[0]],color,width)}
function cross(g,p,color,size=1.25){
  for(const d of [[size,0],[0,size]])line(g,[sub(p,d),add(p,d)],color,.4)
}
function overlay(g,i,history=false){
  if(i===0){
    for(const cup of layout.cups){
      const e=edges.find(e=>e.id===cup.id)
      line(g,outline(e),amber,.49)
      if(history){
        ring(g,cup.old,7,coral,.38)
        line(g,[cup.old,cup.foot],coral,.55)
      }
      cross(g,cup.foot,blue,1.6)
      line(g,[cup.foot,cup.contact],blue,.31)
      ring(g,cup.contact,.8,amber,.45)
    }
    for(const e of edges.filter(e=>e.id>=528&&e.id<=530&&e.enabled))line(g,outline(e),mint)
  }
  if(i===1){
    for(let j=0;j<6;j++){
      const t=trigger(531+j),p=fix.get(255+j)
      for(const e of t.edges)line(g,outline(e),mint,.4)
      const q=project(...t.world,0)
      line(g,[q,project(...t.world,radius)],blue,.3)
      cross(g,q,blue,1)
      if(history){
        const old=layout.pins.find(pt=>pt.label==='fuel-'+(255+j)).from
        ring(g,old,1.1,coral);line(g,[old,q],coral,.34)
      }
      ring(g,p.after,.8,paper,.38)
    }
  }
  if(i===2){
    for(let j=0;j<4;j++){
      const p=fix.get(139+j)
      poly(g,layout.windows[j],blue,.48)
      if(history){
        ring(g,p.before,1.2,coral,.48)
        line(g,[p.before,p.after],coral,.42,[1,.7])
      }
      cross(g,p.after,paper)
    }
    for(const e of edges.filter(e=>e.id===489||e.id===512))
      line(g,outline(e),amber,.4)
  }
}
const get=(name,n)=>frame(path.join(out,name,n+'.bgra'))
function triptych(n,destination){
  const old=get('reference',n),now=get('corrected',n)
  const [c,g]=surface(1760,1930)
  text(g,24,43,'PINBALL-NN    /    PHASE 2.3',21,blue,true)
  text(g,24,91,'部品の位置と当たり判定',36,paper,true)
  text(g,1294,87,n===14707?'04:05.133   •   3,435,500 点':'01:04:33.333   •   65,593,250 点',22,muted)
  for(const [j,s] of ['補正前　Phase 2.2','補正後　Phase 2.3','重ね合わせ　Phase 2.3'].entries()){
    text(g,28+j*574,140,s,22,j===1?mint:paper,true)
  }
  for(let i=0;i<3;i++){
    const y=164+565*i
    for(let j=0;j<3;j++){
      const [crop,ctx]=region(j?now:old,boxes[i],5)
      if(j===2)overlay(ctx,i,true)
      g.drawImage(crop,24+j*574,y)
    }
    text(g,28,y+554,'0'+(i+1)+'     '+headings[i],18,paper,true)
    const detail=['円は銀玉の中心が衝突する境界。青い十字は台座の中心。','緑の枠は通過判定。白い点は発光部の中心。','水色の枠は背景の窓。各ランプに独立した当たり判定はありません。']
    text(g,601,y+554,detail[i],17,muted)
  }
  text(g,24,1902,'赤　補正前の基準位置',18,coral,true)
  text(g,367,1902,'水色　設置面と窓',18,blue,true)
  text(g,713,1902,'緑　通過判定',18,mint,true)
  text(g,1023,1902,'橙　衝突・検出境界',18,amber,true)
  text(g,1498,1902,'元画像の5倍で表示',17,muted)
  png(c,destination)
}
function full(){
  const n=232399
  const corrected=get('corrected',n),reference=get('reference',n)
  const [c,g]=surface(1512,1054)
  for(const [j,source] of [reference,corrected].entries()){
    text(g,16+j*750,42,j?'Phase 2.3    補正後':'Phase 2.2    補正前',22,j?mint:paper,true)
    g.drawImage(source,0,0,730,940,16+j*750,60,730,940)
  }
  text(g,16,1034,'F2   /   seed 10178      01:04:33.333       65,593,250 点',18,muted)
  png(c,path.join(report,'board.png'))
  const [all,ctx]=region(corrected,[0,0,365,470],4)
  drawEdges(ctx)
  for(let i=0;i<3;i++)overlay(ctx,i)
  png(all,path.join(report,'collision.png'))
  const [clean]=region(corrected,[0,0,365,470],2)
  png(clean,path.join(out,'board.png'))
  const [old]=region(reference,[0,0,365,470],2)
  png(old,path.join(out,'old.png'))
  const [raw]=region(board(),[0,0,365,470],2)
  png(raw,path.join(out,'table.png'))
  for(const [name,fn] of Object.entries({
    floor:g=>drawEdges(g,e=>e.mask===1&&e.id<520&&e.id!==105),
    upper:g=>drawEdges(g,e=>e.mask!==1&&e.id<520&&e.id!==105),
    tunnel:g=>drawEdges(g,e=>e.id===105),
    sensors:g=>drawEdges(g,e=>e.id>=520),
    guide:g=>{for(let i=0;i<3;i++)overlay(g,i,true)}
  })){
    const layer=createCanvas(1460,1880),cx=layer.getContext('2d')
    cx.scale(4,4);fn(cx)
    png(layer,path.join(out,name+'.png'))
  }
}
inspect()
triptych(14707,path.join(report,'comparison.png'))
triptych(232399,path.join(out,'original-scene.png'))
full()
