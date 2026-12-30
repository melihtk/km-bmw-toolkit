#pragma once
// Pure host model for a future read-only HMI. No transport or firmware hooks.
#include <stdint.h>
#include <stddef.h>

namespace km_drive {
enum class Signal : uint8_t { oil, coolant, boost_relative, torque, dpf_differential, count };
enum class Unit : uint8_t { celsius, kpa, nm, mbar };
enum class Evidence : uint8_t { unavailable, direct, paired };
struct Sample {
    Signal signal;
    Unit unit;
    int32_t milli; // signed thousandths of the specified unit
    uint64_t received_ms; // monotonic host clock, never a file's UTC timestamp
    Evidence evidence;
    uint16_t pair_ms;
};
struct Range { Unit unit; int32_t lo; int32_t hi; int32_t scale_lo; int32_t scale_hi; };
constexpr size_t count=static_cast<size_t>(Signal::count);
constexpr Range ranges[count]={
    {Unit::celsius,-40000,215000,-40000,220000},
    {Unit::celsius,-40000,215000,-40000,220000},
    {Unit::kpa,-255000,255000,-100000,300000},
    {Unit::nm,-81919000,85196000,-200000,800000},
    {Unit::mbar,-2000000,5000000,-100000,500000}
};

class Panel {
    Sample values[count]={};
    uint64_t last=0;
    bool has_last=false;
public:
    void reset() {
        has_last=false;
        for (size_t i=0;i<count;++i)values[i]=Sample{};
    }
    // Each batch replaces the whole display. An error invalidates every lane.
    bool push(const Sample* data,size_t n,uint64_t now) {
        for (size_t i=0;i<count;++i)values[i]=Sample{};
        if (!data || n==0 || n>count || (has_last && now<=last))return false;
        Sample next[count]={};
        for (size_t j=0;j<n;++j) {
            const Sample& s=data[j];
            const size_t i=static_cast<size_t>(s.signal);
            if (i>=count || next[i].evidence!=Evidence::unavailable)return false;
            const Range& r=ranges[i];
            if (s.unit!=r.unit || s.milli<r.lo || s.milli>r.hi ||
                s.received_ms>now || now-s.received_ms>=2000 ||
                (has_last && s.received_ms<=last))return false;
            const bool pair=s.signal==Signal::boost_relative || s.signal==Signal::torque;
            if (pair ? (s.evidence!=Evidence::paired || s.pair_ms>500)
                     : (s.evidence!=Evidence::direct || s.pair_ms!=0))return false;
            next[i]=s;
        }
        for(size_t i=0;i<count;++i)values[i]=next[i];
        has_last=true;
        last=now;
        return true;
    }
    bool read(Signal key,uint64_t now,int32_t& milli) {
        const size_t i=static_cast<size_t>(key);
        milli=0;
        if (i>=count || !has_last)return false;
        if (now<last) { reset();return false; }
        Sample& s=values[i];
        if (s.evidence==Evidence::unavailable)return false;
        if (now-s.received_ms>=2000) {
            s.evidence=Evidence::unavailable;
            return false;
        }
        milli=s.milli;
        return true;
    }
};
} // namespace km_drive
