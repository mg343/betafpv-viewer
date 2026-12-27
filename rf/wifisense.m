// wifisense (Objective-C port; swiftc on this machine is broken: CLT SwiftBridging modulemap conflict / SDK mismatch)
// Build: clang -O2 -fobjc-arc -framework Foundation -framework CoreWLAN wifisense.m -o wifisense
// Usage:
//   wifisense poll [hz=10] [seconds=60] [out.csv]   high-rate associated-link metrics
//   wifisense scan [count=10] [out.csv]             repeated active scans, per-BSS rows
//   wifisense scanch [count] [out.csv] ch1,ch2,...  scan restricted to given channels (private selector if available)
//   wifisense channels                              supported channel list
//   wifisense methods                               dump ObjC methods of CoreWLAN classes
//   wifisense probe                                 call harmless 0-arg getters on CWInterface
#import <Foundation/Foundation.h>
#import <CoreWLAN/CoreWLAN.h>
#import <objc/runtime.h>
#import <objc/message.h>
#include <unistd.h>

static double now(void) { return [[NSDate date] timeIntervalSince1970]; }
static const char *band(CWChannel *c) {
    if (!c) return "?";
    switch (c.channelBand) { case kCWChannelBand2GHz: return "2.4"; case kCWChannelBand5GHz: return "5"; case kCWChannelBand6GHz: return "6"; default: return "?"; }
}
static const char *width(CWChannel *c) {
    if (!c) return "?";
    switch (c.channelWidth) { case kCWChannelWidth20MHz: return "20"; case kCWChannelWidth40MHz: return "40"; case kCWChannelWidth80MHz: return "80"; case kCWChannelWidth160MHz: return "160"; default: return "?"; }
}
static FILE *openOut(int argc, char **argv, int idx) {
    if (argc > idx) { FILE *f = fopen(argv[idx], "w"); if (!f) { perror("fopen"); exit(1); } return f; }
    return stdout;
}

static void listMethods(Class cls) {
    unsigned n = 0; Method *ml = class_copyMethodList(cls, &n);
    printf("== %s (%u methods)\n", class_getName(cls), n);
    NSMutableArray *a = [NSMutableArray array];
    for (unsigned i = 0; i < n; i++)
        [a addObject:[NSString stringWithFormat:@"%s  %s", sel_getName(method_getName(ml[i])), method_getTypeEncoding(ml[i]) ?: ""]];
    free(ml);
    for (NSString *s in [a sortedArrayUsingSelector:@selector(compare:)]) printf("  %s\n", s.UTF8String);
    unsigned pn = 0; objc_property_t *pl = class_copyPropertyList(cls, &pn);
    printf("== %s properties (%u)\n", class_getName(cls), pn);
    for (unsigned i = 0; i < pn; i++) printf("  @%s  %s\n", property_getName(pl[i]), property_getAttributes(pl[i]));
    free(pl);
}

static NSString *callGetter(id obj, SEL sel, const char *enc) {
    char r = enc[0];
    if (r == 'r') r = enc[1];
    @try {
        switch (r) {
            case '@': { id v = ((id(*)(id, SEL))objc_msgSend)(obj, sel); return v ? [v description] : @"nil"; }
            case 'q': case 'l': return [NSString stringWithFormat:@"%lld", ((long long(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'Q': case 'L': return [NSString stringWithFormat:@"%llu", ((unsigned long long(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'i': return [NSString stringWithFormat:@"%d", ((int(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'I': return [NSString stringWithFormat:@"%u", ((unsigned(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 's': return [NSString stringWithFormat:@"%d", ((short(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'S': return [NSString stringWithFormat:@"%u", ((unsigned short(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'c': case 'C': case 'B': return [NSString stringWithFormat:@"%d", ((unsigned char(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'd': return [NSString stringWithFormat:@"%g", ((double(*)(id, SEL))objc_msgSend)(obj, sel)];
            case 'f': return [NSString stringWithFormat:@"%g", ((float(*)(id, SEL))objc_msgSend)(obj, sel)];
            default: return [NSString stringWithFormat:@"<skip ret %s>", enc];
        }
    } @catch (NSException *e) { return [NSString stringWithFormat:@"<exception %@>", e.reason]; }
}

static void probe(id obj) {
    NSArray *kw = @[@"noise", @"rssi", @"cca", @"interf", @"quality", @"chan", @"busy", @"util", @"energy", @"stat", @"load",
                    @"link", @"rate", @"nss", @"phy", @"tx", @"rx", @"awdl", @"roam", @"beacon", @"perf", @"metric", @"snr", @"report", @"info"];
    NSArray *deny = @[@"set", @"init", @"dealloc", @"disassoc", @"associate", @"start", @"stop", @"scan", @"commit", @"enable", @"disable",
                      @"release", @"retain", @"autorelease", @"_", @".", @"reset", @"trigger", @"join", @"leave", @"remove", @"add", @"clear",
                      @"perform", @"send", @"begin", @"end", @"force", @"request", @"apply", @"invalidate", @"copy", @"mutable"];
    Class c = object_getClass(obj);
    while (c && c != [NSObject class]) {
        unsigned n = 0; Method *ml = class_copyMethodList(c, &n);
        NSMutableArray *rows = [NSMutableArray array];
        for (unsigned i = 0; i < n; i++) {
            SEL sel = method_getName(ml[i]);
            NSString *s = NSStringFromSelector(sel), *l = s.lowercaseString;
            if ([s containsString:@":"]) continue;
            BOOL bad = NO; for (NSString *d in deny) if ([l hasPrefix:d]) { bad = YES; break; }
            if (bad) continue;
            BOOL hit = NO; for (NSString *k in kw) if ([l containsString:k]) { hit = YES; break; }
            if (!hit) continue;
            const char *enc = method_getTypeEncoding(ml[i]) ?: "?";
            NSString *v = [[callGetter(obj, sel, enc) stringByReplacingOccurrencesOfString:@"\n" withString:@" "] copy];
            if (v.length > 600) v = [[v substringToIndex:600] stringByAppendingString:@"..."];
            [rows addObject:[NSString stringWithFormat:@"%s.%@ [%s] = %@", class_getName(c), s, enc, v]];
        }
        free(ml);
        for (NSString *r in [rows sortedArrayUsingSelector:@selector(compare:)]) printf("%s\n", r.UTF8String);
        c = class_getSuperclass(c);
    }
}

static void writeScan(FILE *f, NSSet *nets, double t, int i, double d) {
    NSArray *sorted = [nets.allObjects sortedArrayUsingComparator:^NSComparisonResult(CWNetwork *a, CWNetwork *b) {
        return [@(a.wlanChannel.channelNumber) compare:@(b.wlanChannel.channelNumber)]; }];
    for (CWNetwork *n in sorted) {
        NSString *ssid = [n.ssid ?: @"" stringByReplacingOccurrencesOfString:@"," withString:@";"];
        fprintf(f, "%.3f,%d,%.2f,%s,%s,%ld,%s,%s,%ld,%ld,%ld,%d\n", t, i, d, ssid.UTF8String, (n.bssid ?: @"").UTF8String,
                (long)n.wlanChannel.channelNumber, band(n.wlanChannel), width(n.wlanChannel), (long)n.rssiValue,
                (long)n.noiseMeasurement, (long)n.beaconInterval, n.ibss);
    }
    fflush(f);
}

int main(int argc, char **argv) {
    @autoreleasepool {
        setvbuf(stdout, NULL, _IOLBF, 0);
        const char *mode = argc > 1 ? argv[1] : "poll";
        CWInterface *ifc = [[CWWiFiClient sharedWiFiClient] interface];
        if (!ifc) { fprintf(stderr, "no wifi interface\n"); return 1; }

        if (!strcmp(mode, "methods")) {
            for (NSString *n in @[@"CWInterface", @"CWNetwork", @"CWChannel", @"CWWiFiClient", @"CWConfiguration", @"CWNetworkProfile"]) {
                Class c = NSClassFromString(n); if (c) listMethods(c);
            }
            printf("== runtime class of interface: %s\n", class_getName(object_getClass(ifc)));
        } else if (!strcmp(mode, "probe")) {
            probe(ifc);
            CWChannel *ch = ifc.wlanChannel; if (ch) { printf("--- CWChannel\n"); probe(ch); }
        } else if (!strcmp(mode, "channels")) {
            NSArray *chs = [ifc.supportedWLANChannels.allObjects sortedArrayUsingComparator:^NSComparisonResult(CWChannel *a, CWChannel *b) {
                NSComparisonResult r = [@(a.channelNumber) compare:@(b.channelNumber)]; return r ?: [@(a.channelWidth) compare:@(b.channelWidth)]; }];
            for (CWChannel *c in chs) printf("%ld band=%s width=%s\n", (long)c.channelNumber, band(c), width(c));
        } else if (!strcmp(mode, "poll")) {
            double hz = argc > 2 ? atof(argv[2]) : 10, secs = argc > 3 ? atof(argv[3]) : 60;
            FILE *f = openOut(argc, argv, 4);
            fprintf(f, "ts,rssi,noise,snr,txRate,txPower,channel,band,width,phyMode,interfaceMode,powerOn,serviceActive,call_ms\n");
            double t0 = now(), dt = 1.0 / hz, next = t0;
            while (now() - t0 < secs) {
                double a = now();
                NSInteger r = ifc.rssiValue, n = ifc.noiseMeasurement;
                double tx = ifc.transmitRate; NSInteger tp = ifc.transmitPower;
                CWChannel *ch = ifc.wlanChannel;
                long phy = ifc.activePHYMode, im = ifc.interfaceMode; BOOL po = ifc.powerOn, sa = ifc.serviceActive;
                double b = now();
                fprintf(f, "%.3f,%ld,%ld,%ld,%.1f,%ld,%ld,%s,%s,%ld,%ld,%d,%d,%.1f\n", a, (long)r, (long)n, (long)(r - n), tx, (long)tp,
                        (long)ch.channelNumber, band(ch), width(ch), phy, im, po, sa, (b - a) * 1000);
                fflush(f);
                next += dt; double s = next - now(); if (s > 0) usleep((useconds_t)(s * 1e6));
            }
        } else if (!strcmp(mode, "scan") || !strcmp(mode, "scanch")) {
            int count = argc > 2 ? atoi(argv[2]) : 10;
            FILE *f = openOut(argc, argv, 3);
            fprintf(f, "ts,scan_idx,scan_dur_s,ssid,bssid,channel,band,width,rssi,noise,beaconInterval,ibss\n");
            NSMutableSet *chset = [NSMutableSet set];
            if (!strcmp(mode, "scanch") && argc > 4) {
                NSArray *want = [@(argv[4]) componentsSeparatedByString:@","];
                for (CWChannel *c in ifc.supportedWLANChannels)
                    if ([want containsObject:[@(c.channelNumber) stringValue]] && c.channelWidth == kCWChannelWidth20MHz) [chset addObject:c];
                fprintf(stderr, "scanning %lu channels\n", (unsigned long)chset.count);
            }
            for (int i = 0; i < count; i++) {
                double t = now(); NSError *err = nil;
                NSSet *nets;
                if (chset.count) {
                    // private: -[CWInterface scanForNetworksWithChannels:ssid:bssid:error:]
                    SEL sel = NSSelectorFromString(@"scanForNetworksWithChannels:ssid:bssid:error:");
                    nets = ((id(*)(id, SEL, id, id, id, NSError **))objc_msgSend)(ifc, sel, chset, nil, nil, &err);
                } else nets = [ifc scanForNetworksWithSSID:nil includeHidden:YES error:&err];
                double d = now() - t;
                if (!nets) { fprintf(stderr, "scan %d error: %s\n", i, err.description.UTF8String); sleep(1); continue; }
                writeScan(f, nets, t, i, d);
                fprintf(stderr, "scan %d: %lu BSS in %.2fs\n", i, (unsigned long)nets.count, d);
            }
        } else { fprintf(stderr, "unknown mode\n"); return 2; }
    }
    return 0;
}
