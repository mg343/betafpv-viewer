#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <dlfcn.h>
int main(){@autoreleasepool{ dlopen("/System/Library/PrivateFrameworks/CoreWiFi.framework/CoreWiFi",RTLD_NOW);
 for (NSString *cn in @[@"CWFLinkQualityMetric", @"CWFChannel"]) { Class c=NSClassFromString(cn); unsigned n; objc_property_t*p=class_copyPropertyList(c,&n);
 printf("== %s\n", cn.UTF8String); for(unsigned i=0;i<n;i++) printf("%s %s\n",property_getName(p[i]),property_getAttributes(p[i])); }
 unsigned n; Method *ml=class_copyMethodList(NSClassFromString(@"CWFInterface"),&n);
 for(unsigned i=0;i<n;i++){const char*s=sel_getName(method_getName(ml[i])); if(strcasestr(s,"LinkQuality")||strcasestr(s,"LQM")||strcasestr(s,"monitor")||strcasestr(s,"eventHandler")||strcasestr(s,"scan")) printf("M %s %s\n",s,method_getTypeEncoding(ml[i]));}
}}
