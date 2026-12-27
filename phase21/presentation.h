#pragma once
// Phase 2.1 presentation helpers, included inside namespace display.
inline bool enhanced=false;
inline int clockStop=0;

// Do not touch the alpha mask or pull the surrounding black into edge pixels.
inline void soften(int id,gdrv_bitmap8* b) {
    const bool target=id>=432 && id<=468;
    const int w=b->Width,h=b->Height;
    auto p=b->BmpBufPtr1;
    std::vector<ColorRgba> src(p,p+w*h);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        auto c=src[y*w+x];
        if(!c.Color)continue;
        int r[8],g[8],bl[8],n=0;
        for(int j=std::max(0,y-1);j<=std::min(h-1,y+1);j++)
            for(int i=std::max(0,x-1);i<=std::min(w-1,x+1);i++){
                auto d=src[j*w+i];
                if(!d.Color || (i==x && j==y))continue;
                r[n]=d.GetRed();g[n]=d.GetGreen();bl[n++]=d.GetBlue();
            }
        if(n<2)continue;
        auto mid=[n](int* v){std::sort(v,v+n);return (v[(n-1)/2]+v[n/2])/2;};
        int a=mid(r),b1=mid(g),d=mid(bl);
        int delta=std::abs(a-c.GetRed())+std::abs(b1-c.GetGreen())+std::abs(d-c.GetBlue());
        int k=delta>315?8:delta>155?6:target?2:3;
        if(target && c.GetRed()>c.GetGreen()+40 && c.GetBlue()>c.GetGreen()+40)k=1;
        auto mix=[k](int x,int y){return ((10-k)*x+k*y+5)/10;};
        p[y*w+x]=ColorRgba(mix(c.GetRed(),a),mix(c.GetGreen(),b1),mix(c.GetBlue(),d),c.GetAlpha());
    }
}

// Keep the head and its world coordinates fixed. Fit the telescoping shaft
// into the available rows, sampling its sprite and visual depth together.
inline void fit_shaft(int id,gdrv_bitmap8* b,TPinballTable* t,std::ostream& log) {
    auto z=pb::record_table->GetZMap(id);
    int h=b->Height, rows=H-2-(b->YPosition-t->YOffset);
    if(!z || z->Width!=b->Width || z->Height!=h || rows<6 || rows>=h)std::exit(32);
    log<<"shaft "<<id<<" "<<b->YPosition-t->YOffset<<" "<<h<<" -> "<<rows<<"\n";
    for(int y=4;y<h;y++){
        int from=4+(y-4)*(h-5)/(rows-5);
        for(int x=0;x<b->Width;x++){
            b->BmpBufPtr1[y*b->Stride+x]=y<rows?b->BmpBufPtr1[from*b->Stride+x]:ColorRgba(0);
            z->ZPtr1[y*z->Stride+x]=y<rows?z->ZPtr1[from*z->Stride+x]:65535;
        }
    }
}

inline void clock_and_score(int tick,TPinballTable* table,ColorRgba color){
    char s[32];
    int seconds=(clockStop?clockStop:tick)/120;
    std::snprintf(s,sizeof(s),"%02d:%02d:%02d",seconds/3600,seconds/60%60,seconds%60);
    int x=466;
    for(char ch:std::string(s)){
        glyph(x,86,ch,ch==':'?5:13,18,color,canvas.data(),W);
        x+=ch==':'?8:15;
    }
    auto digits=std::to_string(1000000000LL*table->CurScoreE9+table->CurScore);
    int step=digits.size()>9?13:15;
    x=568-int(digits.size())*step-7*((int(digits.size())-1)/3);
    for(int y=194;y<222;y++)std::fill_n(canvas.data()+y*W+401,170,ColorRgba::Black());
    for(int i=0;i<int(digits.size());i++){
        if(i && (digits.size()-i)%3==0){
            // Use just the lower part of the box for the separator.
            for(int y=213;y<218;y++)std::fill_n(canvas.data()+y*W+x,4,color);
            for(int y=218;y<221;y++)std::fill_n(canvas.data()+y*W+x-(y-217),3,color);
            x+=7;
        }
        glyph(x+1,196,digits[i],step-2,22,color,canvas.data(),W);
        x+=step;
    }
}
