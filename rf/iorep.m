// iorep: read IOReport channels (unprivileged) from the Wi-Fi driver.
// Build: clang -O2 -fobjc-arc -framework Foundation -framework IOKit -lIOReport iorep.m -o iorep
// Usage:
//   iorep list [regex]                         list matching channels (group | subgroup | name | format)
//   iorep dump [regex]                         one-shot sample, print values (simple ints, states w/ residency)
//   iorep poll hz secs out.csv [regex]         sample at hz, write long CSV: ts,group,subgroup,channel,kind,value
//         for simple channels: raw value; for state channels: current/last-entered state name and per-state residency deltas
#import <Foundation/Foundation.h>
#include <unistd.h>

typedef struct __IOReportSubscriptionCF *IOReportSubscriptionRef;
extern CFMutableDictionaryRef IOReportCopyAllChannels(uint64_t, uint64_t);
extern CFMutableDictionaryRef IOReportCopyChannelsInGroup(CFStringRef, CFStringRef, uint64_t, uint64_t, uint64_t);
extern IOReportSubscriptionRef IOReportCreateSubscription(void *, CFMutableDictionaryRef, CFMutableDictionaryRef *, uint64_t, CFTypeRef);
extern CFDictionaryRef IOReportCreateSamples(IOReportSubscriptionRef, CFMutableDictionaryRef, CFTypeRef);
extern void IOReportIterate(CFDictionaryRef, int (^)(CFDictionaryRef));
extern CFStringRef IOReportChannelGetGroup(CFDictionaryRef);
extern CFStringRef IOReportChannelGetSubGroup(CFDictionaryRef);
extern CFStringRef IOReportChannelGetChannelName(CFDictionaryRef);
extern CFStringRef IOReportChannelGetDriverName(CFDictionaryRef);
extern uint64_t IOReportChannelGetChannelID(CFDictionaryRef);
extern int IOReportChannelGetFormat(CFDictionaryRef);
extern int64_t IOReportSimpleGetIntegerValue(CFDictionaryRef, int32_t *);
extern int IOReportStateGetCount(CFDictionaryRef);
extern CFStringRef IOReportStateGetNameForIndex(CFDictionaryRef, int);
extern int64_t IOReportStateGetResidency(CFDictionaryRef, int);
extern uint64_t IOReportStateGetInTransitions(CFDictionaryRef, int);
extern int IOReportStateGetCurrent(CFDictionaryRef);
extern CFStringRef IOReportChannelGetUnitLabel(CFDictionaryRef);
extern void IOReportMergeChannels(CFMutableDictionaryRef, CFMutableDictionaryRef, CFTypeRef);

static NSString *S(CFStringRef s) { return s ? (__bridge NSString *)s : @""; }

// Keep only channels from the WLAN driver matching regex.
static CFMutableDictionaryRef selectChannels(NSRegularExpression *re) {
    CFMutableDictionaryRef all = IOReportCopyAllChannels(0, 0);
    NSMutableDictionary *d = [(__bridge NSDictionary *)all mutableCopy];
    NSArray *chs = d[@"IOReportChannels"];
    NSMutableArray *keep = [NSMutableArray array];
    for (NSDictionary *c in chs) {
        CFDictionaryRef cr = (__bridge CFDictionaryRef)c;
        NSString *drv = S(IOReportChannelGetDriverName(cr));
        NSString *full = [NSString stringWithFormat:@"%@ | %@ | %@", S(IOReportChannelGetGroup(cr)), S(IOReportChannelGetSubGroup(cr)), S(IOReportChannelGetChannelName(cr))];
        if (![drv containsString:@"WLAN"] && ![drv containsString:@"80211"] && ![drv containsString:@"BCM"]) continue;
        if (re && [re numberOfMatchesInString:full options:0 range:NSMakeRange(0, full.length)] == 0) continue;
        [keep addObject:c];
    }
    d[@"IOReportChannels"] = keep;
    CFRelease(all);
    return (__bridge_retained CFMutableDictionaryRef)d;
}

static NSString *fmtName(int f) { switch (f) { case 1: return @"simple"; case 2: return @"state"; case 3: return @"hist"; case 4: return @"simplearray"; default: return [NSString stringWithFormat:@"fmt%d", f]; } }

int main(int argc, char **argv) {
    @autoreleasepool {
        setvbuf(stdout, NULL, _IOLBF, 0);
        const char *mode = argc > 1 ? argv[1] : "list";
        int reIdx = !strcmp(mode, "poll") ? 5 : 2;
        NSRegularExpression *re = argc > reIdx ? [NSRegularExpression regularExpressionWithPattern:@(argv[reIdx]) options:NSRegularExpressionCaseInsensitive error:nil] : nil;
        CFMutableDictionaryRef want = selectChannels(re);
        NSArray *chs = ((__bridge NSDictionary *)want)[@"IOReportChannels"];
        if (!strcmp(mode, "list")) {
            for (NSDictionary *c in chs) {
                CFDictionaryRef cr = (__bridge CFDictionaryRef)c;
                printf("%s | %s | %s | %s | %s | unit=%s\n", S(IOReportChannelGetDriverName(cr)).UTF8String, S(IOReportChannelGetGroup(cr)).UTF8String,
                       S(IOReportChannelGetSubGroup(cr)).UTF8String, S(IOReportChannelGetChannelName(cr)).UTF8String,
                       fmtName(IOReportChannelGetFormat(cr)).UTF8String, S(IOReportChannelGetUnitLabel(cr)).UTF8String);
            }
            fprintf(stderr, "%lu channels\n", (unsigned long)chs.count);
            return 0;
        }
        CFMutableDictionaryRef subbed = NULL;
        IOReportSubscriptionRef sub = IOReportCreateSubscription(NULL, want, &subbed, 0, NULL);
        if (!sub) { fprintf(stderr, "subscription failed\n"); return 1; }
        double hz = 1, secs = 0; FILE *out = stdout;
        BOOL poll = !strcmp(mode, "poll");
        if (poll) {
            hz = atof(argv[2]); secs = atof(argv[3]);
            out = fopen(argv[4], "w"); if (!out) { perror("fopen"); return 1; }
            fprintf(out, "ts,group,subgroup,channel,kind,value\n");
        }
        double t0 = [[NSDate date] timeIntervalSince1970], next = t0;
        do {
            double ts = [[NSDate date] timeIntervalSince1970];
            CFDictionaryRef samp = IOReportCreateSamples(sub, subbed, NULL);
            IOReportIterate(samp, ^int(CFDictionaryRef ch) {
                NSString *g = S(IOReportChannelGetGroup(ch)), *sg = [S(IOReportChannelGetSubGroup(ch)) stringByReplacingOccurrencesOfString:@"," withString:@";"],
                         *n = [S(IOReportChannelGetChannelName(ch)) stringByReplacingOccurrencesOfString:@"," withString:@";"];
                int f = IOReportChannelGetFormat(ch);
                if (f == 1) {
                    int64_t v = IOReportSimpleGetIntegerValue(ch, NULL);
                    if (poll) fprintf(out, "%.3f,%s,%s,%s,simple,%lld\n", ts, g.UTF8String, sg.UTF8String, n.UTF8String, v);
                    else printf("%s | %s | %s = %lld\n", g.UTF8String, sg.UTF8String, n.UTF8String, v);
                } else if (f == 2) {
                    int cnt = IOReportStateGetCount(ch);
                    NSMutableString *st = [NSMutableString string];
                    for (int i = 0; i < cnt; i++) {
                        NSString *sn = [S(IOReportStateGetNameForIndex(ch, i)) stringByReplacingOccurrencesOfString:@"," withString:@";"];
                        int64_t r = IOReportStateGetResidency(ch, i); uint64_t tr = IOReportStateGetInTransitions(ch, i);
                        if (poll) fprintf(out, "%.3f,%s,%s,%s,state:%s,%lld;%llu\n", ts, g.UTF8String, sg.UTF8String, n.UTF8String, sn.UTF8String, r, tr);
                        else [st appendFormat:@" [%@ res=%lld in=%llu]", sn, r, tr];
                    }
                    if (!poll) printf("%s | %s | %s (state)%s\n", g.UTF8String, sg.UTF8String, n.UTF8String, st.UTF8String);
                } else if (!poll) {
                    printf("%s | %s | %s (%s)\n", g.UTF8String, sg.UTF8String, n.UTF8String, fmtName(f).UTF8String);
                }
                return 0;
            });
            CFRelease(samp);
            if (poll) fflush(out);
            next += 1.0 / hz; double s = next - [[NSDate date] timeIntervalSince1970]; if (s > 0) usleep((useconds_t)(s * 1e6));
        } while (poll && [[NSDate date] timeIntervalSince1970] - t0 < secs);
    }
    return 0;
}
