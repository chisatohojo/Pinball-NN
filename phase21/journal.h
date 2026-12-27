#pragma once
#include <fstream>
#include <chrono>

static const char* mission=nullptr;
void award(const char* name){mission=name;}

struct Journal {
    const std::string dir=std::string(std::getenv("TRACE_DIR"))+"/";
    std::ofstream changes{dir+"timeline.csv"};
    TPinballComponent* ranks;
    long long prev=-1;
    int remaining=-1,level=-1,extra=-1,drain=-1;
    explicit Journal(TPinballTable* t):ranks(t->find_component("middle_circle")){
        if(!changes || !ranks)std::exit(31);
        changes<<"tick,score,remaining,extra,rank,drain,mission,x,y,dx,dy,left,right\n";
    }
    void step(TPinballTable* t,int tick,Gate& gate,int shots,int moving,int presses){
        long long score=1000000000LL*t->CurScoreE9+t->CurScore;
        int rank=ranks->Message(MessageCode::TLightGroupGetOnCount,0);
        if(score!=prev || remaining!=t->BallCount || extra!=t->ExtraBalls || level!=rank ||
           drain!=t->BallInDrainFlag || mission || tick%120==0 || pb::game_mode!=GameModes::InGame){
            prev=score;remaining=t->BallCount;level=rank;extra=t->ExtraBalls;drain=t->BallInDrainFlag;
            auto b=t->BallList.front();
            changes<<tick<<','<<score<<','<<remaining<<','<<extra<<','<<rank<<','<<drain<<','
                   <<(mission?mission:"")<<','<<b->Position.X<<','<<b->Position.Y<<','
                   <<b->Direction.X<<','<<b->Direction.Y<<','<<gate.accepted[0]<<','<<gate.accepted[1]<<'\n';
            mission=nullptr;
        }
        if(tick==432000){
            std::ofstream f(dir+"hour.txt");
            f<<score<<' '<<tick<<' '<<moving<<' '<<shots<<' '<<presses<<' '<<(pb::game_mode==GameModes::GameOver)<<'\n';
            gate.report(f);
        }
        if(tick%12000==0 || pb::game_mode!=GameModes::InGame)
            std::ofstream(dir+"current.txt")<<tick<<' '<<score;
    }
};
