#pragma once
#include <array>
#include <cmath>

namespace cadet_ai {
// Same policy on both sides. x and vx point from the pivot towards the other flipper.
struct Policy {
    std::array<float,65> w{}; // 6 inputs, 8 tanh units, 1 threshold, including biases
    bool press(const std::array<float,6>& x) const {
        float sum = w[64];
        for (int i=0; i<8; ++i) {
            float a=w[7*i+6];
            for (int j=0; j<6; ++j) a+=x[j]*w[7*i+j];
            sum+=w[56+i]*std::tanh(a);
        }
        return sum>0;
    }
};
}
