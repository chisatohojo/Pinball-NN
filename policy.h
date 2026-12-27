#pragma once
#include <array>
#include <cmath>

namespace cadet_ai {
// Same policy on both sides. x and vx point from the pivot towards the other flipper.
struct Policy {
    int hidden = 8;
    std::array<float,8*32+1> w{};
    bool press(const std::array<float,6>& x) const {
        float sum = w[8*hidden];
        for (int i=0; i<hidden; ++i) {
            float a=w[7*i+6];
            for (int j=0; j<6; ++j) a+=x[j]*w[7*i+j];
            sum+=w[7*hidden+i]*std::tanh(a);
        }
        return sum>0;
    }
};
}
