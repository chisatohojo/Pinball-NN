#pragma once
#include "proj.h"
#include "loader.h"
#include <set>
#include <sstream>
#include <cctype>
#ifdef PINBALL_RENDER_AUDIT
#include "phase22/scene.h"
#endif

// Presentation only. No writes to the DAT or game state.
namespace display {
inline bool enabled=false, fixed=false, live=false;
inline FILE* stream=nullptr;
inline std::string directory;
inline int start=0,stop=0;
inline std::set<int> shots;
inline std::vector<ColorRgba> canvas;
constexpr int W=600,H=416;

inline void glyph(int x,int y,int ch,int w,int h,ColorRgba color,ColorRgba* dst,int stride) {
    const auto b=score::msg_fontp->Chars[ch];
    if(!b || !b->Width) return;
#ifdef PINBALL_RENDER_AUDIT
    if(scene22::active && ch=='1' && w>7){
        x+=(w-5)/2;
        w=5;
    }
#endif
    for(int j=0;j<h;j++) for(int i=0;i<w;i++)
        if(b->BmpBufPtr1[j*b->Height/h*b->Stride+i*b->Width/w].Color)
            dst[(j+y)*stride+i+x]=color;
}
inline void label(int x,int y,const std::string& s,ColorRgba color) {
    for(unsigned char ch:s){
        auto bmp=score::msg_fontp->Chars[ch];
        if(!bmp) continue;
        if(x+bmp->Width>W || y+bmp->Height>H) return;
        glyph(x,y,ch,bmp->Width,bmp->Height,color,canvas.data(),W);
        x+=bmp->Width+score::msg_fontp->GapWidth;
    }
}
#include "phase21/presentation.h"
// Fit the existing bitmap glyphs without changing the lifetime or text of messages.
inline void message(TTextBox* box) {
    auto x=box->OffsetX,y=box->OffsetY,w=box->Width,h=box->Height;
    for(int j=y;j<y+h;j++) std::fill_n(canvas.data()+W*j+x,w,ColorRgba::Black());
    if(!box->CurrentMessage || !box->CurrentMessage->Text)return;
    auto color=enhanced?ColorRgba(255,242,180,255):ColorRgba(255,230,134,255);
    const int gap=enhanced?3:1;
    for(int height=20;height>=7;--height){
        auto width=[=](unsigned char ch){
            auto b=score::msg_fontp->Chars[ch&127];
            return b ? std::max(1,b->Width*height/b->Height)+1 : 0;
        };
        std::istringstream words(box->CurrentMessage->Text);
        std::vector<std::string> lines(1);
        int used=0;
        for(std::string word;words>>word;){
            int length=0;
            for(char ch:word)length+=width(ch);
            if(used && used+width(' ')+length>w){lines.emplace_back();used=0;}
            if(used){lines.back()+=' ';used+=width(' ');}
            for(char ch:word){
                if(used+width(ch)>w){lines.emplace_back();used=0;}
                lines.back()+=ch;used+=width(ch);
            }
        }
        if(int(lines.size())*(height+gap)-gap+1>h)continue;
        for(auto& line:lines){
            int off=0;
            for(unsigned char ch:line){
                if(width(ch)>1)glyph(x+off,y,ch&127,width(ch)-1,height,color,canvas.data(),W);
                off+=width(ch);
            }
            y+=height+gap;
        }
        break;
    }
}
inline void initialize(const std::string& dir){
    live=dir.empty();
    std::ofstream audit;
    int style=1;
    if(live) fixed=true;
    else {
        std::ifstream settings(dir+"draw.txt");
        if(!settings) return;
        directory=dir;
        settings>>style>>start>>stop;
        fixed=style!=0;
        enhanced=style==2;
        int f;
        while(settings>>f) shots.insert(f);
        audit.open(dir+"draw.log");
    }
#ifdef PINBALL_RENDER_AUDIT
    if(live)style=3;
#ifdef PINBALL_ALIGNMENT
    if(live)style=5;
#endif
    scene22::init(style);
    enhanced=style>=2;
#endif
    enabled=true;
    auto table=pb::MainTable;
    for(auto component:table->FlipperList){
        for(int key=800;key<=802;++key){
            auto p=loader::query_float_attribute(component->GroupIndex,0,key);
            auto xy=proj::xform_to_2d(vector3{p[0],p[1],0});
            audit<<component->GroupName<<" "<<key<<" "<<xy.X<<" "<<xy.Y<<"\n";
        }
    }
    for(auto box:{pb::MissTextBox,pb::InfoTextBox})
        audit<<"text "<<box->OffsetX<<" "<<box->OffsetY<<" "<<box->Width<<" "<<box->Height<<"\n";
    if(fixed){
        // Open Cadet font1 has ten copies of a ball. Use the engine's message font.
        for(int ch=32;ch<128;ch++){
            auto b=score::msg_fontp->Chars[ch];
            if(!b) continue;
            for(int j=0;j<b->Height*b->Width;j++)
                if(b->BmpBufPtr1[j].Color)b->BmpBufPtr1[j]=ColorRgba(255,222,111,255);
        }
        for(int i=0;i<10;i++){
            auto b=pb::record_table->GetBitmap(5+i);
            std::fill_n(b->BmpBufPtr1,b->Width*b->Height,ColorRgba(0));
            glyph(1,0,'0'+i,13,22,ColorRgba(255,220,80,255),b->BmpBufPtr1,b->Stride);
        }
        // Palette 255 forces pure white. For noisy metal only, resolve those samples
        // from the median brightness of covered, non-white neighbours.
        for(int id=372;id<=508;++id){
            if(id>428 && id<469 && (!enhanced || id<432)) continue;
            auto b=pb::record_table->GetBitmap(id);
            if(!b) continue;
            auto p=b->BmpBufPtr1;
            std::vector<ColorRgba> src(p,p+b->Width*b->Height);
            int count=0;
            for(int y=0;y<b->Height;y++)for(int x=0;x<b->Width;x++){
                int k=y*b->Width+x;
                if(src[k].Color!=0xffffffffu && src[k].Color!=0xffc0c0c0u) continue;
                std::vector<ColorRgba> choices;
                for(int v=std::max(0,y-1);v<=std::min(b->Height-1,y+1);v++)
                    for(int u=std::max(0,x-1);u<=std::min(b->Width-1,x+1);u++){
                        auto color=src[v*b->Width+u];
                        if(color.Color && color.Color!=0xffffffffu && color.Color!=0xffc0c0c0u)choices.push_back(color);
                    }
                if(choices.size()>=2){
                    std::sort(choices.begin(),choices.end(),[](ColorRgba a,ColorRgba b){return a.GetGreen()<b.GetGreen();});
                    p[k]=choices[choices.size()/2];count++;
                }
            }
            if(enhanced && (id<=468 || (id>=473 && id<=480)))soften(id,b);
            if(style==2 && id>=473 && id<=480)fit_shaft(id,b,table,audit);
            audit<<"palette "<<id<<" "<<count<<"\n";
        }
    }
    if(stop>start){
        std::ifstream cfg(dir+"encoder.txt");
        std::string preset;std::getline(cfg,preset);
        const std::string enc=preset=="cpu"?"libx264 -crf 15 -preset veryfast -threads 6":"h264_nvenc -preset p4 -rc vbr -cq 15 -b:v 0";
        std::string shape="600x416",filter="scale=1558:1080:flags=bicubic,pad=1920:1080:180:0:black";
#ifdef PINBALL_RENDER_AUDIT
        if(scene22::active){
            shape="1200x940";
            filter="scale=1378:1080:flags=lanczos,pad=1920:1080:270:0:black";
        }
#endif
        const std::string cmd="..\\build\\phase2-ffmpeg.exe -loglevel error -y -f rawvideo -pixel_format bgra "
            "-video_size "+shape+" -framerate 60 -i - -filter_threads 4 -vf "+filter+",setsar=1,format=yuv420p "
            "-an -c:v "+enc+" -movflags +faststart \""+dir+"raw.mp4\"";
        stream=_popen(cmd.c_str(),"wb");
        if(!stream)std::exit(27);
    }
}
inline void present(int tick,int held,TPinballTable* t){
    if(!enabled)return;
    const int number=(tick-1)/2;
    bool writing=stream && number>=start && number<stop;
    if(!live&&!writing&&!shots.count(number))return;
    auto screen=render::vscreen;
    if(screen->Width!=W||screen->Height!=H) std::exit(28);
    canvas.assign(screen->BmpBufPtr1,screen->BmpBufPtr1+W*H);
    if(fixed){
        ColorRgba white(228,234,240,255),yellow(255,222,111,255),off(119,130,143,255);
        char timer[16];
        std::snprintf(timer,sizeof(timer),"%02d:%02d",tick/7200,tick/120%60);
        label(405,86,"TIME",white);
        if(!enhanced)label(494,86,timer,yellow);
        label(405,117,"L",held&1?yellow:off);label(421,117,held&1?"ON":"--",held&1?yellow:off);
        label(499,117,"R",held&2?yellow:off);label(516,117,held&2?"ON":"--",held&2?yellow:off);
        label(405,154,"BALL",white);
        message(pb::MissTextBox);
        message(pb::InfoTextBox);
        // Single player. Erase the separate player-number digit next to the score.
        for(int y=197;y<219;y++)std::fill_n(canvas.data()+W*y+403,15,ColorRgba::Black());
        // The engine erases the ball-count field on game over.
        if(t->BallCount<=0)glyph(554,152,'0'+t->MaxBallCount,13,22,yellow,canvas.data(),W);
        // Last-tick bonus may arrive after the engine's score refresh.
        std::string score=std::to_string(t->CurScore);
        for(int y=197;y<219;y++) std::fill_n(canvas.data()+W*y+433,135,ColorRgba::Black());
        int x=568-15*int(score.size());
        for(char ch:score){glyph(x+1,197,ch,13,22,yellow,canvas.data(),W);x+=15;}
        if(enhanced)clock_and_score(tick,t,yellow);
    }
    auto pixels=&canvas;
#ifdef PINBALL_RENDER_AUDIT
    if(scene22::active){
        scene22::compose(t,canvas);
        pixels=&scene22::frame;
    }
#endif
    if(shots.count(number)){
        std::ofstream file(directory+std::to_string(number)+".bgra",std::ios::binary);
        file.write((char*)pixels->data(),pixels->size()*4);
    }
    if(writing){
        if(fwrite(pixels->data(),4,pixels->size(),stream)!=pixels->size())std::exit(29);
        if(number%30==0)std::ofstream(directory+"frames.done")<<number-start+1;
    }
}
inline void show(){
    // Present the same composed frame as the movie. Restore the game buffer
    // before the next physics step and incremental sprite repaint.
    auto screen=render::vscreen;
    auto original=screen->BmpBufPtr1;
    screen->BmpBufPtr1=canvas.data();
    render::PresentVScreen();
    screen->BmpBufPtr1=original;
}
inline void finish(){
    if(stream&&_pclose(stream)!=0)std::exit(30);
}
}
