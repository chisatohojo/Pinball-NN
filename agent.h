#pragma once
#include "TPinballTable.h"
#include "TBall.h"
#include "TFlipper.h"
#include "TFlipperEdge.h"
#include "policy.h"
#include <iostream>
#include <random>

namespace cadet_ai {
inline float ratio(float a, float b) {
    return std::fabs(b)>0.00001f ? std::tanh(a/b) : 0.0f;
}
inline int decide(const Policy& net, TBall* ball, TFlipperEdge* l, TFlipperEdge* r) {
    if (!ball || !ball->ActiveFlag) return 0;
    int bits=0;
    for (int i=0; i<2; ++i) {
        auto a=i?r:l, b=i?l:r;
        float dx=b->RotOrigin.X-a->RotOrigin.X;
        float speed=pb::BallMaxSpeed*0.4f;
        if (net.press({{
            ratio(ball->Position.X-a->RotOrigin.X,dx*0.5f),
            ratio(ball->Position.Y-a->RotOrigin.Y,std::fabs(dx)*0.5f),
            ratio(ball->Direction.X*ball->Speed,dx>0?speed:-speed),
            ratio(ball->Direction.Y*ball->Speed,speed),
            ratio(a->CurrentAngle,a->AngleMax),
            ratio(b->CurrentAngle,b->AngleMax)}})) bits|=1<<i;
    }
    return bits;
}
inline void keys(TPinballTable* t, int before, int after) {
    using M=MessageCode;
    if ((before^after)&1) t->Message((after&1)?M::LeftFlipperInputPressed:M::LeftFlipperInputReleased,pb::time_now);
    if ((before^after)&2) t->Message((after&2)?M::RightFlipperInputPressed:M::RightFlipperInputReleased,pb::time_now);
}
inline int play(SDL_Window* window, SDL_Renderer* renderer, bool watch) {
    auto& in=std::cin;
    unsigned seed;
    int seconds, mode;
    Policy net;
    if (!(in>>seed>>seconds>>mode>>net.hidden) || seconds<1 || seconds>3600 || pb::FullTiltMode) return 11;
    if (net.hidden!=8 && net.hidden!=16 && net.hidden!=32) return 12;
    for (int i=0; i<=8*net.hidden; ++i)
        if (!(in>>net.w[i]) || !std::isfinite(net.w[i])) return 12;
    std::string actions;
    std::mt19937 randomAction(seed);
    std::srand(seed);
    pb::replay_level(false);
    auto t=pb::MainTable;
    if (!t || !t->FlipperL || !t->FlipperR || t->BallList.empty()) return 13;
    auto l=t->FlipperL->FlipperEdge, r=t->FlipperR->FlipperEdge;
    if (!l || !r) return 14;
    if (watch) fullscrn::window_size_changed();
    const int hz=120;
    int tick=0, held=0, ready=0, shots=0, cooldown=0, presses=0, moving=0;
    const auto start=std::chrono::steady_clock::now();
    while (tick<hz*seconds && pb::game_mode==GameModes::InGame) {
        if (tick% (watch?2:60)==0) {
            SDL_Event e;
            while (SDL_PollEvent(&e)) {
                if (e.type==SDL_QUIT || (e.type==SDL_KEYDOWN && e.key.keysym.sym==SDLK_ESCAPE)) return 15;
                if (watch && e.type==SDL_WINDOWEVENT && e.window.event==SDL_WINDOWEVENT_SIZE_CHANGED)
                    fullscrn::window_size_changed();
            }
        }
        auto ball=t->BallList.front();
        if (cooldown) --cooldown;
        bool atLauncher=ball->ActiveFlag &&
            std::fabs(ball->Position.X-t->PlungerPosition.X)<2.0f*ball->Radius &&
            std::fabs(ball->Position.Y-t->PlungerPosition.Y)<12.0f*ball->Radius;
        if (atLauncher && !cooldown) {
            if (++ready>=hz/2) {
                pb::launch_ball();
                ++shots;
                cooldown=hz;
                ready=0;
            }
        } else ready=0;
        if (ball->ActiveFlag && !atLauncher && ball->Speed>1.0f) ++moving;
        if (tick%2==0) {
            int action=mode==1 ? int(randomAction()&3u) : decide(net,ball,l,r);
            actions.push_back(char('0'+action));
            if (action & ~held) ++presses;
            keys(t,held,action);
            held=action;
        }
        pb::frame(1000.0f/hz);
        ++tick;
        if (watch && tick%2==0) {
            if (tick%12==0) {
                std::string title="NN   |   "+std::to_string(t->CurScore)+" pts   |   "+(held&1?"L":"-")+"  "+(held&2?"R":"-");
                SDL_SetWindowTitle(window,title.c_str());
            }
            SDL_RenderClear(renderer);
            render::PresentVScreen();
            SDL_RenderPresent(renderer);
            std::this_thread::sleep_until(start+std::chrono::microseconds(1000000LL*tick/hz));
        }
    }
    auto& out=std::cout;
    out<<"\nRESULT "<<(1000000000LL*t->CurScoreE9+t->CurScore)<<' '<<tick<<' '<<moving<<' '<<shots<<' '<<presses<<' '<<(pb::game_mode==GameModes::GameOver)<<'\n';
    out<<"ACTIONS "<<actions<<std::endl;
    return out?0:16;
}
}
