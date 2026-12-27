#pragma once
#include "TTextBox.h"
#include "GroupData.h"
#include "gdrv.h"
#include <fstream>
#include <iomanip>
#include "phase2/display.h"
#ifdef PINBALL_ALIGNMENT
#include "phase23/inspect.h"
#endif

namespace observer {
std::ofstream log_frames,log_sounds;
std::unordered_map<gdrv_bitmap8*,int> ids;
int frame_tick=0;
#ifdef PINBALL_RENDER_AUDIT
#include "phase22/geometry.h"
#endif

void init(){
    std::string dir=std::string(std::getenv("TRACE_DIR"))+"/";
    display::initialize(dir);
    log_frames.open(dir+"frames.tsv");
    log_sounds.open(dir+"events.tsv");
    for(auto group:pb::record_table->Groups)
        if(auto bmp=group->GetBitmap(0)) ids[bmp]=group->GroupId;
#ifdef PINBALL_RENDER_AUDIT
    geometry::start(dir);
#endif
#ifdef PINBALL_ALIGNMENT
    survey::read(pb::MainTable,dir,ids);
#endif
}
std::string message(TTextBox* box){
    if(!box || !box->CurrentMessage || !box->CurrentMessage->Text) return "";
    std::string s=box->CurrentMessage->Text;
    for(auto& c:s) if(c=='\r'||c=='\n'||c=='\t') c=' ';
    return s;
}
void frame(TPinballTable* t,int tick,int held,char code){
#ifdef PINBALL_RENDER_AUDIT
    geometry::sample(t,tick,ids);
#endif
    auto left=t->FlipperL->FlipperEdge,right=t->FlipperR->FlipperEdge;
    log_frames<<tick<<'\t'<<t->CurScore<<'\t'<<std::min(t->MaxBallCount,t->MaxBallCount-t->BallCount+1)
        <<'\t'<<((code-'A')>>2)<<'\t'<<held<<'\t'<<left->CurrentAngle/left->AngleMax
        <<'\t'<<right->CurrentAngle/right->AngleMax<<'\t'<<message(pb::MissTextBox)
        <<'\t'<<message(pb::InfoTextBox)<<'\t';
    for(auto comp:t->ComponentList){
        auto s=comp->RenderSprite;
        if(s && s->Bmp && s->VisualType!=VisualTypes::Ball){
            auto p=ids.find(s->Bmp);
            if(p!=ids.end()) log_frames<<p->second<<' ';
        }
    }
    log_frames<<'\t';
    for(auto b:t->BallList){
        auto s=b->RenderSprite;
        if (s && s->Bmp && b->ActiveFlag)
            log_frames<<ids.at(s->Bmp)<<','<<s->BmpRect.XPosition<<','<<s->BmpRect.YPosition<<' ';
    }
    log_frames<<'\n';
    display::present(tick,held,t);
    frame_tick=tick;
}
}
void log_sound(int group){
    if(observer::log_sounds.is_open()) observer::log_sounds<<observer::frame_tick<<'\t'<<group<<'\n';
}
