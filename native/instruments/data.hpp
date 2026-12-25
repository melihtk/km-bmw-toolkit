// SPDX-License-Identifier: GPL-3.0-only
// Fixed storage, integer units. CDS messages only, no access to diagnostic services.
#pragma once
namespace km {
inline unsigned timestamp(unsigned seconds,unsigned ns) {
    if (ns>=1000000000u) return 0;
    const unsigned ms=seconds*1000u+ns/1000000u;
    // Zero denotes an unavailable clock, not the instant of counter wrap.
    return ms?ms:1u;
}
enum Channel { RPM, TORQUE, ENGINE, OIL, SPEED, OUTSIDE, TANK, RANGE, COUNT };
enum Feed { REV, LOAD, TEMP, VELOCITY, AMBIENT, FUEL, FEEDS };
struct Topic { const char *name, *key, *first, *second; Channel a, b; unsigned interval, ttl; };
static const Topic topics[FEEDS] = {
    {"engine.RPMSpeed","RPMSpeed",0,0,RPM,COUNT,250,2200},
    {"engine.torque","torque",0,0,TORQUE,COUNT,250,2200},
    {"engine.temperature","temperature","engine","oil",ENGINE,OIL,1000,5500},
    {"driving.speedActual","speedActual",0,0,SPEED,COUNT,500,2600},
    {"sensors.temperatureExterior","temperatureExterior",0,0,OUTSIDE,COUNT,1000,6500},
    {"sensors.fuel","fuel","tanklevel","range",TANK,RANGE,1000,6500}
};
struct Unit { const char *label, *suffix; int low, high; };
static const Unit units[COUNT] = {
    {"Drehzahl"," U/min",0,9000}, {"Drehmoment"," Nm",-999,2000},
    {"Motor"," \260C",-40,200}, {"Motor\xf6l"," \260C",-40,200},
    {"Tempo"," km/h",0,400}, {"Au\337en"," \260C",-60,70},
    {"Tank"," l",0,99}, {"Reichweite"," km",0,3000}
};
static const int absent = -32768;
struct Pair { int a, b; };
// CDS torque and RPM samples are independent. Require a recent pair, reject
// overrun and show an estimate only. 9549.3 rpm Nm per kW, 7023.5 per metric PS.
struct Power { int kw,ps; };
inline Power estimate(int rev,int torque,unsigned now,unsigned tr,unsigned tq) {
    const unsigned a=now-tr,b=now-tq;
    if (!now || !tr || !tq || rev<=0 || rev>units[RPM].high ||
        torque<0 || torque>units[TORQUE].high || a>800 || b>800 ||
        (a>b?a-b:b-a)>400) return {absent,absent};
    const unsigned product=unsigned(rev)*unsigned(torque);
    // At most 18,000,000. Scaling by 100 stays within 32 bits.
    return {int((product*100u+477465u)/954930u),int((product*100u+351175u)/702350u)};
}
inline bool same(const char *a, const char *b) {
    while (*a && *a == *b) { ++a; ++b; }
    return *a == *b;
}

// Accept the scalar and flat nested numeric objects used by these six topics.
// Reject duplicate keys, partial documents, non-numbers and out-of-range values.
class Reader {
    const unsigned short *s;
    static bool digit(unsigned n) { return n >= '0' && n <= '9'; }
    void ws() { while (*s == 32 || *s == 10 || *s == 13 || *s == 9) ++s; }
    bool take(unsigned c) { ws(); if (*s != c) return false; ++s; return true; }
    bool key(char *out) {
        if (!take('"')) return false;
        unsigned i=0;
        while (*s != '"') {
            if (*s < 32 || *s > 126 || *s == '\\' || i == 30) return false;
            out[i++]=char(*s++);
        }
        ++s; out[i]=0;
        return i && take(':');
    }
    bool number(Channel channel, int &out) {
        ws(); out=absent;
        if (channel==COUNT && s[0]=='t' && s[1]=='r' && s[2]=='u' && s[3]=='e') {s+=4;return true;}
        if (channel==COUNT && s[0]=='f' && s[1]=='a' && s[2]=='l' && s[3]=='s' && s[4]=='e') {s+=5;return true;}
        if (*s=='n') {
            if (s[1]!='u' || s[2]!='l' || s[3]!='l') return false;
            s+=4; return true;
        }
        bool neg=*s=='-';
        if (neg) ++s;
        if (!digit(*s) || (*s=='0' && digit(s[1]))) return false;
        int magnitude=0;
        while (digit(*s)) {
            if (magnitude>99999) return false;
            magnitude=magnitude*10+(*s++-'0');
        }
        bool round=false, fraction=false;
        if (*s=='.') {
            ++s;
            if (!digit(*s)) return false;
            round=*s>='5';
            while (digit(*s)) { if (*s!='0') fraction=true; ++s; }
        }
        if (channel==COUNT) return true;
        int raw=neg ? -magnitude:magnitude;
        const Unit &u=units[channel];
        if (raw>=u.low && raw<=u.high && !(fraction && raw==(neg?u.low:u.high))) {
            out=raw+(round ? (neg?-1:1):0);
        }
        return true;
    }
public:
    explicit Reader(const unsigned short *p):s(p) {}
    Pair parse(const Topic &t) {
        const Pair empty={absent,absent};
        if (!s) return empty;
        unsigned n=0;
        while (n<256 && s[n]) ++n;
        if (n==256) return empty;
        Pair result=empty;
        char name[32];
        if (!take('{') || !key(name) || !same(name,t.key)) return empty;
        if (!t.first) {
            if (!number(t.a,result.a)) return empty;
        } else {
            if (!take('{')) return empty;
            char keys[12][32];
            unsigned used=0;
            do {
                if (used==12 || !key(keys[used])) return empty;
                const char *k=keys[used];
                for (unsigned j=0;j<used;++j) if (same(k,keys[j])) return empty;
                ++used;
                int discard;
                bool ok = same(k,t.first) ? number(t.a,result.a) :
                          same(k,t.second) ? number(t.b,result.b) : number(COUNT,discard);
                if (!ok) return empty;
            } while (take(','));
            if (!take('}')) return empty;
        }
        if (!take('}')) return empty;
        ws();
        return *s ? empty : result;
    }
};

struct Line {
    char text[48];
    unsigned n;
    void add(const char *p) {
        while (*p && n<sizeof(text)-1) text[n++]=*p++;
        text[n]=0;
    }
    void number(int v,const char *suffix) {
        if (v==absent) {add("--"); return;}
        unsigned mag=unsigned(v);
        if (v<0) {add("-"); mag=0u-mag;}
        char b[3*sizeof(unsigned)+1]; unsigned i=sizeof(b)-1; b[i]=0;
        do { b[--i]=char('0'+mag%10); mag/=10; } while(mag);
        add(b+i); add(suffix);
    }
    void value(Channel c,int v) { number(v,units[c].suffix); }
};
} // namespace km
