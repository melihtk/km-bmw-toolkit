// Host-only fixtures, never linked into KM Desktop.
#include "model.hpp"
#include <cassert>
#include <cstdio>
using namespace km_drive;
int main() {
    Panel p;
    int32_t value=5;
    assert(!p.read(Signal::oil,0,value) && value==0);
    Sample inputs[]={
        {Signal::oil,Unit::celsius,97000,100,Evidence::direct,0},
        {Signal::coolant,Unit::celsius,90000,100,Evidence::direct,0},
        {Signal::boost_relative,Unit::kpa,83000,100,Evidence::paired,32},
        {Signal::torque,Unit::nm,280000,100,Evidence::paired,32},
        {Signal::dpf_differential,Unit::mbar,0,100,Evidence::direct,0}
    };
    assert(p.push(inputs,count,100));
    for(size_t i=0;i<count;++i) {
        assert(p.read(inputs[i].signal,2099,value));
        assert(value==inputs[i].milli);
        assert(!p.read(inputs[i].signal,2100,value));
        assert(!p.read(inputs[i].signal,101,value));
    }
    assert(!p.push(inputs,count,101));
    p.reset();
    assert(p.push(inputs,1,101));
    assert(!p.read(Signal::torque,101,value));
    inputs[1]=inputs[0];
    inputs[0].received_ms=inputs[1].received_ms=110;
    assert(!p.push(inputs,2,110));
    assert(!p.read(Signal::oil,110,value));
    inputs[0].unit=Unit::kpa;
    assert(!p.push(inputs,1,111));
    p.reset();
    inputs[3].pair_ms=501;
    assert(!p.push(inputs+3,1,100));
    assert(!p.push(inputs+2,1,99));
    assert(!p.push(inputs+2,1,2100));
    assert(p.push(inputs+2,1,100));
    assert(!p.read(Signal::boost_relative,99,value));
    assert(!p.read(Signal::boost_relative,101,value));
    std::puts("KM Drive native host: units, pairing, expiry, invalidation OK");
    return 0;
}
