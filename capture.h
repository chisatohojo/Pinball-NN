#pragma once
// Used only by the offline renderer. The simulation and policy stay in agent.h.
#include "gdrv.h"
#define NOMINMAX
#include <windows.h>

namespace capture {
constexpr int W=768, H=432;
struct Movie {
    FILE* pipe=nullptr;
    FILE* log=nullptr;
    HDC dc=nullptr;
    HBITMAP bitmap=nullptr;
    void* pixels=nullptr;
    HFONT small, body, number;
    int lastScore=-1, lastHeld=-1, lastSecond=-1;

    void text(int x, int y, HFONT font, COLORREF color, const std::string& s) {
        SelectObject(dc,font);
        SetTextColor(dc,color);
        TextOutA(dc,x,y,s.c_str(),(int)s.size());
    }
    void box(int x, int y, int w, int h, COLORREF color) {
        RECT rect{x,y,x+w,y+h};
        SetDCBrushColor(dc,color);
        FillRect(dc,&rect,(HBRUSH)GetStockObject(DC_BRUSH));
    }
    HFONT font(int height, const char* family="Segoe UI") {
        return CreateFontA(-height,0,0,0,FW_BOLD,0,0,0,DEFAULT_CHARSET,
                           OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,0,family);
    }
    static constexpr COLORREF bg=RGB(12,18,33), fg=RGB(238,244,255);
    static constexpr COLORREF dim=RGB(146,170,201), bright=RGB(75,241,201);
    bool open() {
        pipe=_popen("encoder.exe -loglevel error -y -f rawvideo -pixel_format bgra "
                    "-video_size 768x432 -framerate 60 -i - -an -vf tpad=stop_mode=clone:stop_duration=3 -c:v libx264 -threads 4 "
                    "-preset ultrafast -crf 15 -pix_fmt yuv420p -movflags +faststart replay.mp4","wb");
        log=fopen("timeline.csv","w");
        if (!pipe || !log) return false;
        fprintf(log,"frame,tick,score,left,right\n");
        BITMAPINFO info{};
        auto& h=info.bmiHeader;
        h.biSize=sizeof(h); h.biWidth=W; h.biHeight=-H; h.biPlanes=1; h.biBitCount=32;
        dc=CreateCompatibleDC(nullptr);
        bitmap=CreateDIBSection(dc,&info,DIB_RGB_COLORS,&pixels,nullptr,0);
        if (!dc || !bitmap) return false;
        SelectObject(dc,bitmap);
        SetBkMode(dc,TRANSPARENT);
        small=font(12); body=font(18); number=font(24,"Consolas");
        box(0,0,W,H,bg);
        box(625,25,24,3,bright);
        text(625,36,body,fg,"PINBALL / NN");
        text(625,66,small,dim,SDL_getenv("MOVIE_LABEL"));
        text(625,116,small,dim,"SCORE");
        text(625,191,small,dim,"PLAY TIME");
        text(625,267,small,dim,"NN INPUT   /   60 Hz");
        text(625,366,small,dim,SDL_getenv("MOVIE_SEED"));
        text(625,390,small,dim,"OPEN CADET");
        return true;
    }
    bool frame(int tick, int score, int held) {
        auto v=render::vscreen;
        if (v->Width!=600 || v->Height!=416) return false;
        if (lastScore!=score) {
            box(623,134,145,32,bg);
            auto s=std::to_string(score);
            for (int i=(int)s.size()-3; i>0; i-=3) s.insert(i,",");
            text(624,136,number,bright,s);
            lastScore=score;
        }
        if (lastSecond!=tick/120) {
            lastSecond=tick/120;
            char s[16];
            snprintf(s,sizeof(s),"%02d:%02d",lastSecond/60,lastSecond%60);
            box(623,209,132,32,bg);
            text(624,211,number,fg,s);
        }
        if (lastHeld!=held) {
            for (int i=0;i<2;++i) {
                bool down=(held & (1<<i))!=0;
                box(625+68*i,292,60,40,down?bright:RGB(34,46,68));
                text(649+68*i,300,body,down?bg:fg,i?"R":"L");
            }
            lastHeld=held;
        }
        GdiFlush();
        for (int y=0;y<416;++y)
            memcpy((uint32_t*)pixels+(8+y)*W+8,v->BmpBufPtr1+y*600,600*4);
        fprintf(log,"%d,%d,%d,%d,%d\n",(tick-1)/2,tick,score,held&1,held>>1);
        return fwrite(pixels,4,W*H,pipe)==W*H;
    }
    bool finish() {
        fclose(log);
        DeleteDC(dc); DeleteObject(bitmap);
        DeleteObject(body); DeleteObject(number); DeleteObject(small);
        return _pclose(pipe)==0;
    }
};
}
