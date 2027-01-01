#include "metallib.h"
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include <array>
#include <cstdint>
int main(int argc,char** argv) {
    if(argc!=5)return 1;
    const std::array<const char*,3> names={"imp_compute_3d_test_compute_main","imp_prefix_sum_test_compute_main","imp_threadgroup_sizing_test_compute_main"};
    std::array<std::vector<uint8_t>,3> air;
    std::array<mtlb::Function,3> funcs;
    for(unsigned i=0;i<3;i++){
        std::ifstream f(argv[i+1],std::ios::binary);
        air[i]=std::vector<uint8_t>(std::istreambuf_iterator<char>(f),{});
        if(air[i].size()<20||air[i][0]!=0xde||air[i][1]!=0xc0||air[i][2]!=0x17||air[i][3]!=0x0b)return 2;
        auto &fn=funcs[i];fn.name=names[i];fn.type=mtlb::FunctionType::Kernel;fn.air={2,7};fn.language={3,1};
        fn.bitcode=air[i].data();fn.bitcode_size=air[i].size();
    }
    auto target=mtlb::make_target(mtlb::Platform::IOS,{18,0});
    std::vector<uint8_t> bytes(mtlb::library_size(funcs.data(),funcs.size()));
    if(mtlb::write(bytes.data(),target,funcs.data(),funcs.size())!=bytes.size())return 3;
    std::ofstream o(argv[4],std::ios::binary);o.write(reinterpret_cast<const char*>(bytes.data()),bytes.size());
    return !o;
}