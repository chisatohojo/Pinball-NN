#pragma once
#include <string>

// Gate NN levels at decision time, never synthesize a press after a release.
struct Gate {
    int condition;
    int last[2] = {-120,-120};
    int accepted[2]{}, denied[2]{}, down[2]{};
    std::string trace;
    explicit Gate(int mode):condition(mode) {}

    int filter(int tick, int request, int held, float left, float right) {
        int actual = request;
        for (int i=0;i<2;++i) {
            const int bit = 1<<i;
            if (!(request & bit)) continue;
            if (!(held & bit)) {
                const bool blocked = (condition==1 && (tick-last[i])*1000 < 120*120)
                    || (condition==2 && (i ? right : left)!=0.0f);
                if (blocked) {
                    actual &= ~bit;
                    ++denied[i];
                    continue;
                }
                last[i] = tick;
                ++accepted[i];
            }
            ++down[i];
        }
        trace.push_back(char('A'+(request<<2)+actual));
        return actual;
    }

    void report(std::ostream& out) {
        out<<"GATE "<<accepted[0]<<" "<<accepted[1]<<" "<<denied[0]<<" "<<denied[1]
           <<" "<<down[0]<<" "<<down[1]<<"\nTRACE "<<trace<<std::endl;
    }
};
