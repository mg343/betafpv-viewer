#import <Foundation/Foundation.h>
#import <CoreWLAN/CoreWLAN.h>
#import <objc/runtime.h>
#import <objc/message.h>
int main(int argc,char**argv){@autoreleasepool{
 CWInterface *i=[[CWWiFiClient sharedWiFiClient] interface];
 id cf=((id(*)(id,SEL))objc_msgSend)(i,@selector(corewifi));
 Class c = cf ? [cf class] : NSClassFromString(@"CWFInterface");
 printf("class %s obj=%p\n", class_getName(c), cf);
 unsigned n=0; Method *ml=class_copyMethodList(c,&n);
 for(unsigned k=0;k<n;k++) printf("%s %s\n", sel_getName(method_getName(ml[k])), method_getTypeEncoding(ml[k]));
}}
