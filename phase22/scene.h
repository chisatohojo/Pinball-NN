#pragma once
// A presentation-only composite. Coordinates are still those of the original
// engine; nothing below writes to a component, its depth map or its texture.
namespace scene22 {
using C=ColorRgba;
constexpr int width=1200,height=940;
struct Piece {int w,h,dx=0,dy=0;std::vector<C> pixels;};
inline Piece pieces[542];
inline std::unordered_map<gdrv_bitmap8*,int> ids;
inline std::vector<C> frame(width*height,C::Black());
inline bool active=false;
inline SDL_Texture* texture=nullptr;
#ifdef PINBALL_ALIGNMENT
inline bool aligned=false;
inline unsigned char occlusion[730*940];
#endif

inline void init(int style){
    active=style==3||style==4;
    const char* pack=style==3?"../out22/restore.pack":"../out22/studio.pack";
#ifdef PINBALL_ALIGNMENT
    aligned=style==5;
    active=active||aligned;
    pack=aligned?"../out23/aligned.pack":"../out23/restore.pack";
#endif
    if(!active)return;
    std::ifstream file(pack,std::ios::binary);
    if(!file)std::exit(42);
#ifdef PINBALL_ALIGNMENT
    if(aligned&&!file.read((char*)occlusion,sizeof(occlusion)))std::exit(42);
#endif
    int meta[3],count=0;
    while(file.read((char*)meta,12)){
        int id=meta[0];
        if(id<107||id>537)std::exit(43);
        auto bmp=pb::record_table->GetBitmap(id);
        if(!bmp||bmp->Width*2!=meta[1]||bmp->Height*2!=meta[2])std::exit(44);
        ids[bmp]=id;
        auto &p=pieces[id];
#ifdef PINBALL_ALIGNMENT
        if(aligned){
            int delta[2];
            if(!file.read((char*)delta,8))std::exit(43);
            p.dx=delta[0];p.dy=delta[1];
        }
#endif
        p.w=meta[1];p.h=meta[2];p.pixels.resize(p.w*p.h);
        if(!file.read((char*)p.pixels.data(),4*p.w*p.h))std::exit(45);
        count++;
    }
    if(count!=307)std::exit(46);
}

// Edges of the opaque overpass traced in table 107 coordinates. The
// background itself has a constant depth, including the raised track.
inline bool underDeck(int x,int y){
    struct Span {int y,left,right;};
    static constexpr Span rows[]={{129,77,99},{136,64,111},{143,59,86},
      {151,57,77},{166,56,78},{181,53,97},{209,48,96},{233,46,94},
      {242,49,93},{250,60,86},{259,62,81},{278,61,79},{284,67,73}};
    if(y<129||y>=284||x<46||x>111)return false;
    for(int i=1;i<int(std::size(rows));i++){
        auto a=rows[i-1],b=rows[i];
        if(y>b.y)continue;
        int dy=b.y-a.y,k=y-a.y;
        return x*dy>=a.left*(dy-k)+b.left*k && x*dy<=a.right*(dy-k)+b.right*k;
    }
    return false;
}
inline void blend(int id,int x,int y,int limit=height,bool lowerBall=false){
    auto &p=pieces[id];
    x+=p.dx;y+=p.dy;
    for(int j=std::max(-y,0);j<std::min(p.h,limit-y);j++){
        for(int i=std::max(-x,0);i<std::min(p.w,730-x);i++){
            auto src=p.pixels[p.w*j+i];
            int a=src.GetAlpha();
            if(!a)continue;
            if(lowerBall){
#ifdef PINBALL_ALIGNMENT
                if(aligned){if(occlusion[(j+y)*730+i+x])continue;}
                else
#endif
                if(underDeck((i+x)/2,(j+y)/2))continue;
            }
            auto &dst=frame[(y+j)*width+x+i];
            if(a==255){dst=src;continue;}
            auto mix=[a](int l,int r){return (l*a+r*(255-a)+127)/255;};
            dst=C(mix(src.GetRed(),dst.GetRed()),mix(src.GetGreen(),dst.GetGreen()),mix(src.GetBlue(),dst.GetBlue()),255);
        }
    }
}
inline int layer(int id){
    if(id>=520 || (id>=115 && id<=260))return 0; // embedded lamps/rollovers
    if(id>=481&&id<=496)return 3; // spinner on its axle
    if(id>=405&&id<=428)return 2; // elevated bumper caps
    return 1;
}
struct Draw {int id,x,y;};
inline void compose(TPinballTable* t,const std::vector<C>& panel){
    const auto& deck=pieces[107];
    for(int j=0;j<height;j++)std::copy_n(deck.pixels.data()+j*730,730,frame.data()+j*width);
    // Retain the original panel and font, aligned with the top of the table.
    for(int y=0;y<416;y++)for(int x=365;x<600;x++){
        int k=2*y*width+2*x;
        frame[k]=frame[k+1]=frame[k+width]=frame[k+width+1]=panel[y*600+x];
    }
    std::vector<Draw> layers[4];
    for(auto c:t->ComponentList){
        auto s=c->RenderSprite;
        if(!s||!s->Bmp||s->VisualType==VisualTypes::Ball)continue;
        int id=ids.at(s->Bmp);
        layers[layer(id)].push_back({id,2*s->BmpRect.XPosition,2*s->BmpRect.YPosition});
    }
    auto draw=[&](int l){for(auto d:layers[l])blend(d.id,d.x,d.y);};
    // In this DAT all non-transparent hardware and lights have the same
    // 4096 depth. Preserve real occlusion by the raised deck only below it.
    auto balls=[&](bool raised){
        for(auto b:t->BallList){
            auto s=b->RenderSprite;
            if(!b->ActiveFlag||!s||!s->Bmp||(b->CollisionMask==4)!=raised)continue;
            auto xy=proj::xform_to_2d(b->Position);
            // Read the same size thresholds as TBall::Repaint without
            // changing Z. A timer may have relocated the ball since repaint.
            auto depth=proj::z_distance(b->Position);
            int i=0;
            while(i<6 && b->VisualZArray[i]>depth)++i;
            auto &p=pieces[108+i];
            // The foreground rail covers the bottom of the drain.
            blend(108+i,2*(xy.X-p.w/4),2*(xy.Y-p.h/4),2*415,b->CollisionMask==1);
        }
    };
    draw(0);
    draw(1);
    balls(false);
    draw(2);
    balls(true);
    draw(3);
}
inline void show(SDL_Renderer* renderer){
    if(!renderer)std::exit(47);
    if(!texture)texture=SDL_CreateTexture(renderer,SDL_PIXELFORMAT_ARGB8888,SDL_TEXTUREACCESS_STREAMING,width,height);
    if(!texture||SDL_UpdateTexture(texture,nullptr,frame.data(),4*width)!=0)std::exit(48);
    int w,h;
    SDL_GetRendererOutputSize(renderer,&w,&h);
    double k=std::min(double(w)/width,double(h)/height);
    SDL_Rect d{(w-int(width*k))/2,(h-int(height*k))/2,int(width*k),int(height*k)};
    SDL_RenderCopy(renderer,texture,nullptr,&d);
}
}
