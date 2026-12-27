#pragma once
#include "TTableLayer.h"
#include "TEdgeBox.h"
#include "TLine.h"
#include "TCircle.h"
#include "TRamp.h"
#include <set>

// Inspect the constructed collision grid, including sensor boundaries, the
// ball-radius offsets, and edges owned outside TCollisionComponent::EdgeList.
// No collision routines or game messages are invoked here.
namespace survey {
inline void read(TPinballTable* table,const std::string& dir,
                 const std::unordered_map<gdrv_bitmap8*,int>& ids){
    std::ofstream edges(dir+"edges.csv"),parts(dir+"parts.csv"),ramps(dir+"planes.csv");
    edges<<std::setprecision(9)<<"id,mask,type,x,y,u,v,r,plane,enabled\n";
    parts<<"id,name,state,bitmap,x,y\n";
    ramps<<std::setprecision(9)<<"id,mask,plane,a,b,c,x1,y1,x2,y2,x3,y3\n";
    if(!edges||!parts||!ramps)std::exit(51);
    for(auto c:table->ComponentList){
        auto id=c->GroupIndex;
        auto list=c->ListBitmap;
        auto n=list?list->size():0;
        for(size_t j=0;j<n||j==0;++j){
            auto p=n?list->at(j).Bmp:nullptr;
            parts<<id<<','<<(c->GroupName?c->GroupName:"")<<','<<j<<',';
            if(p)parts<<ids.at(p)<<','<<p->XPosition-table->XOffset<<','<<p->YPosition-table->YOffset;
            else parts<<",,";
            parts<<'\n';
        }
        if(auto r=dynamic_cast<TRamp*>(c)){
            for(int i=0;i<r->RampPlaneCount;i++){
                const auto& p=r->RampPlane[i];
                auto z=p.BallCollisionOffset;
                ramps<<id<<','<<r->CollisionGroup<<','<<i<<','<<z.X<<','<<z.Y<<','<<z.Z;
                for(auto v:{p.V1,p.V2,p.V3})ramps<<','<<v.X<<','<<v.Y;
                ramps<<'\n';
            }
        }
    }
    auto grid=TTableLayer::edge_manager;
    std::set<const TEdgeSegment*> seen;
    for(int k=0;k<grid->MaxBoxX*grid->MaxBoxY;k++){
        for(auto e:grid->BoxArray[k].EdgeList){
            if(!seen.insert(e).second)continue;
            auto c=e->CollisionComponent;
            int plane=-1;
            if(auto r=dynamic_cast<TRamp*>(c))
                for(int i=0;i<r->RampPlaneCount;i++)if(e->WallValue==r->RampPlane+i)plane=i;
            auto emit=[&](const char* type,float x,float y,float u,float v,float radius){
                edges<<c->GroupIndex<<','<<e->CollisionGroup<<','<<type<<','<<x<<','<<y<<','
                     <<u<<','<<v<<','<<radius<<','<<plane<<','
                     <<int(e->ActiveFlagPtr && *e->ActiveFlagPtr)<<'\n';
            };
            if(auto l=dynamic_cast<TLine*>(e))emit("line",l->X0,l->Y0,l->X1,l->Y1,0);
            else if(auto a=dynamic_cast<TCircle*>(e)){
                auto p=a->Circle;
                emit("circle",p.Center.X,p.Center.Y,0,0,std::sqrt(p.RadiusSq));
            }else if(auto f=dynamic_cast<TFlipperEdge*>(e)){
                // Initial pose. Copy the unrotated endpoints, never call set_control_points.
                for(auto s:{std::make_pair(f->A1Src,f->A2Src),std::make_pair(f->B1Src,f->B2Src)})
                    emit("line",s.first.X,s.first.Y,s.second.X,s.second.Y,0);
                emit("circle",f->RotOrigin.X,f->RotOrigin.Y,0,0,f->CirclebaseRadius);
                emit("circle",f->T1Src.X,f->T1Src.Y,0,0,f->CircleT1Radius);
            }else std::exit(52);
        }
    }
    std::ofstream meta(dir+"grid.txt");
    meta<<std::setprecision(9)<<table->CollisionCompOffset<<' '<<seen.size()<<' '<<table->ComponentList.size();
}
}
