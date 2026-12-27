#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <dlfcn.h>
int main(){@autoreleasepool{ dlopen("/System/Library/PrivateFrameworks/CoreWiFi.framework/CoreWiFi",RTLD_NOW);
 for (NSString *cn in @[@"CWFScanParameters", @"CWFScanResult", @"CWFChannelInfo",@"CWFChannelStatistics"]) { Class c=NSClassFromString(cn); if(!c){printf("no %s\n",cn.UTF8String);continue;} unsigned n; objc_property_t*p=class_copyPropertyList(c,&n);
 printf("== %s\n", cn.UTF8String); for(unsigned i=0;i<n;i++) printf("%s %s\n",property_getName(p[i]),property_getAttributes(p[i])); }
}}
