// vtxsense: best-available unprivileged RF energy sensor for a 5.8 GHz analog VTX on a MacBook (BCM4388).
// Loop: (optionally) passive-scan a few target channels via CoreWLAN, then read the Wi-Fi driver's IOReport
// per-channel "CCA Last Reported" (% busy) and "Noise Last Reported" (dBm) for those channels, plus
// associated-link metrics (RSSI, noise, txRate, LQM CCA/interference, Rx CRS glitches, OFDM desense).
// Does NOT change association. Scans briefly take the radio off-channel (~100 ms per DFS channel).
//
// Build: clang -O2 -fobjc-arc -framework Foundation -framework CoreWLAN -lIOReport vtxsense.m -o vtxsense
// Usage: vtxsense [seconds=60] [out.csv|-] [channels=132,136,149] [scan_period_s=10.5 (0=never scan)] [sample_hz=5]
#import <Foundation/Foundation.h>
#import <CoreWLAN/CoreWLAN.h>
#import <objc/runtime.h>
#import <objc/message.h>
#import <dlfcn.h>
#include <unistd.h>

typedef struct __IOReportSubscriptionCF *IOReportSubscriptionRef;
extern CFMutableDictionaryRef IOReportCopyAllChannels(uint64_t, uint64_t);
extern IOReportSubscriptionRef IOReportCreateSubscription(void *, CFMutableDictionaryRef, CFMutableDictionaryRef *, uint64_t, CFTypeRef);
extern CFDictionaryRef IOReportCreateSamples(IOReportSubscriptionRef, CFMutableDictionaryRef, CFTypeRef);
extern void IOReportIterate(CFDictionaryRef, int (^)(CFDictionaryRef));
extern CFStringRef IOReportChannelGetGroup(CFDictionaryRef);
extern CFStringRef IOReportChannelGetSubGroup(CFDictionaryRef);
extern CFStringRef IOReportChannelGetChannelName(CFDictionaryRef);
extern CFStringRef IOReportChannelGetDriverName(CFDictionaryRef);
extern int IOReportChannelGetFormat(CFDictionaryRef);
extern int64_t IOReportSimpleGetIntegerValue(CFDictionaryRef, int32_t *);
static NSString *S(CFStringRef s) { return s ? (__bridge NSString *)s : @""; }
static double now(void) { return [[NSDate date] timeIntervalSince1970]; }

int main(int argc, char **argv) {
    @autoreleasepool {
        setvbuf(stdout, NULL, _IOLBF, 0);
        double secs = argc > 1 ? atof(argv[1]) : 60;
        FILE *out = (argc > 2 && strcmp(argv[2], "-")) ? fopen(argv[2], "w") : stdout;
        NSArray<NSString *> *targets = [@(argc > 3 ? argv[3] : "132,136,149") componentsSeparatedByString:@","];
        double scanPeriod = argc > 4 ? atof(argv[4]) : 10.5; BOOL doScan = scanPeriod > 0;
        double sampleHz = argc > 5 ? atof(argv[5]) : 5;

        CWInterface *ifc = [[CWWiFiClient sharedWiFiClient] interface];
        NSMutableSet *chset = [NSMutableSet set];
        for (CWChannel *c in ifc.supportedWLANChannels)
            if ([targets containsObject:[@(c.channelNumber) stringValue]] && c.channelWidth == kCWChannelWidth20MHz &&
                c.channelBand != kCWChannelBand6GHz && !(c.channelBand == kCWChannelBand2GHz && c.channelNumber > 14 )) [chset addObject:c];
        SEL scanSel = NSSelectorFromString(@"scanForNetworksWithChannels:ssid:bssid:error:");

        dlopen("/System/Library/PrivateFrameworks/CoreWiFi.framework/CoreWiFi", RTLD_NOW);
        id cf = [[NSClassFromString(@"CWFInterface") alloc] init];
        ((void (*)(id, SEL))objc_msgSend)(cf, @selector(activate));

        // IOReport channel selection
        NSMutableSet *wantNames = [NSMutableSet setWithArray:@[@"Rx CRS glitches", @"CCA (%) excluding own traffic", @"Interface Interference CCA",
                                                             @"Interface OBSS CCA", @"Interface Avgerage CCA", @"OFDM Desense Value", @"Noise Floor Value"]];
        NSMutableArray *chCols = [NSMutableArray array];
        for (NSString *t in targets) {
            NSString *cca = [NSString stringWithFormat:@"Channel CCA %3d", t.intValue], *nz = [NSString stringWithFormat:@"Channel Noise %3d", t.intValue];
            [wantNames addObject:cca]; [wantNames addObject:nz]; [chCols addObject:cca]; [chCols addObject:nz];
        }
        CFMutableDictionaryRef all = IOReportCopyAllChannels(0, 0);
        NSMutableDictionary *d = [(__bridge NSDictionary *)all mutableCopy];
        NSMutableArray *keep = [NSMutableArray array];
        for (NSDictionary *c in d[@"IOReportChannels"]) {
            CFDictionaryRef cr = (__bridge CFDictionaryRef)c;
            if (IOReportChannelGetFormat(cr) != 1) continue;
            NSString *drv = S(IOReportChannelGetDriverName(cr)), *g = S(IOReportChannelGetGroup(cr)), *sg = S(IOReportChannelGetSubGroup(cr));
            if (![drv containsString:@"WLAN"] && ![drv containsString:@"80211"]) continue;
            if ([g hasPrefix:@"Interface awdl"]) continue;
            if ([g isEqualToString:@"Interface en0 Peer FF:FF:FF:FF:FF:FF"]) continue;
            NSString *n = S(IOReportChannelGetChannelName(cr));
            if ([g isEqualToString:@"Channel"] && ![sg hasSuffix:@"Last Reported"]) continue;
            if ([wantNames containsObject:n]) [keep addObject:c];
        }
        d[@"IOReportChannels"] = keep; CFRelease(all);
        CFMutableDictionaryRef want = (__bridge_retained CFMutableDictionaryRef)d, subbed = NULL;
        IOReportSubscriptionRef sub = IOReportCreateSubscription(NULL, want, &subbed, 0, NULL);
        if (!sub) { fprintf(stderr, "IOReport subscription failed\n"); return 1; }

        NSArray *linkCols = @[@"Rx CRS glitches", @"CCA (%) excluding own traffic", @"Interface Interference CCA", @"Interface OBSS CCA",
                              @"Interface Avgerage CCA", @"OFDM Desense Value", @"Noise Floor Value"];
        NSMutableString *hdr = [NSMutableString stringWithString:@"ts,scan_ok,scan_dur_s,rssi,noise,txRate,lqm_cca,lqm_ccaOther,lqm_interf,lqm_age_s"];
        for (NSString *c in linkCols) [hdr appendFormat:@",%@", [[c stringByReplacingOccurrencesOfString:@" " withString:@"_"] stringByReplacingOccurrencesOfString:@"(%)" withString:@"pct"]];
        for (NSString *c in chCols) [hdr appendFormat:@",%@", [[c stringByReplacingOccurrencesOfString:@"  " withString:@" "] stringByReplacingOccurrencesOfString:@" " withString:@"_"]];
        fprintf(out, "%s\n", [hdr stringByReplacingOccurrencesOfString:@"__" withString:@"_"].UTF8String);
        fprintf(stderr, "scanning %lu channels: %s; %lu IOReport channels\n", (unsigned long)chset.count, [targets componentsJoinedByString:@","].UTF8String, (unsigned long)keep.count);

        NSRegularExpression *reCCA = [NSRegularExpression regularExpressionWithPattern:@"cca=([0-9.]+)%.*ccaOtherTotal=(\\d+) interferenceTotal=(\\d+)" options:0 error:nil];
        // airportd throttles unentitled scans (~1 per 10 s; faster attempts return EBUSY "Resource busy").
        double t0 = now(), lastScanTry = 0, next = t0;
        int scanOK = 0;
        while (now() - t0 < secs) {
            double a = now(), dur = 0; scanOK = 0;
            if (doScan && chset.count && a - lastScanTry >= scanPeriod) {
                lastScanTry = a;
                NSError *err = nil;
                id r = ((id (*)(id, SEL, id, id, id, NSError **))objc_msgSend)(ifc, scanSel, chset, nil, nil, &err);
                dur = now() - a;
                scanOK = (r && !err) ? 1 : -1;
                if (err) fprintf(stderr, "%.1f scan err: %s\n", a - t0, err.localizedDescription.UTF8String);
                else usleep(300000); // give the driver a moment to post per-channel CCA
            }
            next += 1.0 / sampleHz; double sl = next - now(); if (sl > 0) usleep((useconds_t)(sl * 1e6)); else next = now();
            double ts = now();
            NSMutableDictionary *vals = [NSMutableDictionary dictionary];
            CFDictionaryRef samp = IOReportCreateSamples(sub, subbed, NULL);
            IOReportIterate(samp, ^int(CFDictionaryRef ch) { vals[S(IOReportChannelGetChannelName(ch))] = @(IOReportSimpleGetIntegerValue(ch, NULL)); return 0; });
            CFRelease(samp);
            id lqm = ((id (*)(id, SEL))objc_msgSend)(cf, @selector(cachedLinkQualityMetric));
            NSString *ld = lqm ? [lqm description] : @"";
            NSTextCheckingResult *m = [reCCA firstMatchInString:ld options:0 range:NSMakeRange(0, ld.length)];
            NSDate *up = lqm ? [lqm valueForKey:@"updatedAt"] : nil;
            NSMutableString *row = [NSMutableString stringWithFormat:@"%.3f,%d,%.3f,%ld,%ld,%.0f,%@,%@,%@,%.1f", ts, scanOK, dur, (long)ifc.rssiValue, (long)ifc.noiseMeasurement, ifc.transmitRate,
                                    m ? [ld substringWithRange:[m rangeAtIndex:1]] : @"", m ? [ld substringWithRange:[m rangeAtIndex:2]] : @"",
                                    m ? [ld substringWithRange:[m rangeAtIndex:3]] : @"", up ? ts - up.timeIntervalSince1970 : -1.0];
            for (NSString *c in linkCols) [row appendFormat:@",%@", vals[c] ?: @""];
            for (NSString *c in chCols) [row appendFormat:@",%@", vals[c] ?: @""];
            fprintf(out, "%s\n", row.UTF8String); fflush(out);
        }
        ((void (*)(id, SEL))objc_msgSend)(cf, @selector(invalidate));
    }
    return 0;
}
