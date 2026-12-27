#import <Foundation/Foundation.h>
#import <CoreWLAN/CoreWLAN.h>
#import <objc/runtime.h>
#import <objc/message.h>
int main(int argc,char**argv){@autoreleasepool{
 CWInterface *i=[[CWWiFiClient sharedWiFiClient] interface];
 for(int k=1;k<argc;k++){ id v=((id(*)(id,SEL))objc_msgSend)(i,NSSelectorFromString([NSString stringWithUTF8String:argv[k]])); printf("=== %s (%s)\n%s\n",argv[k],class_getName([v class]),[[v description] UTF8String]);}
 id cf=((id(*)(id,SEL))objc_msgSend)(i,@selector(corewifi)); printf("corewifi class: %s\n", class_getName([cf class]));
}}
