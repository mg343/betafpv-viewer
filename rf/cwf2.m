#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <objc/message.h>
#import <dlfcn.h>
int main(int argc,char**argv){@autoreleasepool{
 dlopen("/System/Library/PrivateFrameworks/CoreWiFi.framework/CoreWiFi",RTLD_NOW);
 Class C=NSClassFromString(@"CWFInterface"); id cf=[[C alloc] init];
 ((void(*)(id,SEL))objc_msgSend)(cf,@selector(activate));
 printf("activated=%d name=%s\n", ((BOOL(*)(id,SEL))objc_msgSend)(cf,@selector(isActivated)), [[((id(*)(id,SEL))objc_msgSend)(cf,@selector(interfaceName)) description] UTF8String]);
 for(int k=1;k<argc;k++){ SEL s=NSSelectorFromString([NSString stringWithUTF8String:argv[k]]);
  Method m=class_getInstanceMethod(C,s); if(!m){printf("=== %s: no method\n",argv[k]);continue;}
  const char*e=method_getTypeEncoding(m);
  if(e[0]=='@'){ id v=((id(*)(id,SEL))objc_msgSend)(cf,s); printf("=== %s (%s)\n%s\n",argv[k],class_getName([v class]),[[v description] UTF8String]);}
  else if(e[0]=='d'){ printf("=== %s = %g\n",argv[k],((double(*)(id,SEL))objc_msgSend)(cf,s));}
  else { printf("=== %s [%s] = %lld\n",argv[k],e,((long long(*)(id,SEL))objc_msgSend)(cf,s));}
 }
 ((void(*)(id,SEL))objc_msgSend)(cf,@selector(invalidate));
}}
