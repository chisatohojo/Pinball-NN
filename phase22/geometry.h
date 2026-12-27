// Observe all runtime sprite placements. Never ask the game to repaint a ball:
// TBall::Repaint also updates its physical Z.
namespace geometry {
std::ofstream balls,summary;
struct Entry {
    int frames=0,position=0,size=0,depth=0;
};
Entry stats[542];
struct Finish{
    ~Finish(){
        if(!summary.is_open())return;
        for(int i=0;i<542;i++)if(stats[i].frames){
            auto &r=stats[i];
            summary<<i<<','<<r.frames<<','<<r.position<<','<<r.size<<','<<r.depth<<'\n';
        }
    }
} finish;
void start(const std::string& dir){
    balls.open(dir+"balls.csv");
    balls<<"tick,id,x,y,depth,worldX,worldY,worldZ,group,floor_overlap\n";
    summary.open(dir+"positions.csv");
    summary<<"id,frames,wrong_position,wrong_size,wrong_depth\n";
}
bool overlaps(render_sprite* a,render_sprite* b){
    auto r=a->BmpRect,s=b->BmpRect;
    int x0=std::max(r.XPosition,s.XPosition),y0=std::max(r.YPosition,s.YPosition);
    int x1=std::min(r.XPosition+r.Width,s.XPosition+s.Width);
    int y1=std::min(r.YPosition+r.Height,s.YPosition+s.Height);
    auto solid=[](gdrv_bitmap8* p,int x,int y){
        return p->IndexedBmpPtr[(p->Height-1-y)*p->IndexedStride+x]!=0;
    };
    for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++)
        if(solid(a->Bmp,x-r.XPosition,y-r.YPosition)&&solid(b->Bmp,x-s.XPosition,y-s.YPosition))return true;
    return false;
}
void sample(TPinballTable* t,int tick,const std::unordered_map<gdrv_bitmap8*,int>& ids){
    bool floor=false;
    for(auto c:t->ComponentList){
        auto s=c->RenderSprite;
        if(!s || !s->Bmp || s->VisualType==VisualTypes::Ball)continue;
        auto bmp=s->Bmp;
        auto id=ids.at(bmp);
        auto &r=stats[id];
        auto rect=s->BmpRect;
        r.frames++;
        r.position+=(rect.XPosition!=bmp->XPosition-t->XOffset || rect.YPosition!=bmp->YPosition-t->YOffset);
        r.size+=(rect.Width!=bmp->Width || rect.Height!=bmp->Height);
        r.depth+=s->ZMap!=pb::record_table->GetZMap(id);
        if(!floor && scene22::layer(id)==0)for(auto b:t->BallList){
            auto q=b->RenderSprite;
            if(b->ActiveFlag && q && q->Bmp && q->Depth>4096 && overlaps(q,s)){floor=true;break;}
        }
    }
    for(auto b:t->BallList){
        auto s=b->RenderSprite;
        if(!b->ActiveFlag || !s || !s->Bmp)continue;
        auto bmp=s->Bmp;
        auto id=ids.at(bmp);
        auto &r=stats[id];
        auto rect=s->BmpRect;
        auto p=proj::xform_to_2d(b->Position);
        r.frames++;
        r.position+=(rect.XPosition!=p.X-bmp->Width/2 || rect.YPosition!=p.Y-bmp->Height/2);
        r.size+=(rect.Width!=bmp->Width || rect.Height!=bmp->Height);
        r.depth+=s->Depth!=proj::NormalizeDepth(proj::z_distance(b->Position));
        balls<<tick<<','<<id<<','<<rect.XPosition<<','<<rect.YPosition<<','<<s->Depth<<','
             <<b->Position.X<<','<<b->Position.Y<<','<<b->Position.Z<<','<<b->CollisionMask<<','<<floor<<'\n';
    }
}
}
