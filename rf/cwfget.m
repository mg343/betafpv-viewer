#import <Foundation/Foundation.h>
#import <CoreWLAN/CoreWLAN.h>
#import <objc/runtime.h>
#import <objc/message.h>
int main(int argc,char**argv){@autoreleasepool{
 CWInterface *i=[[CWWiFiClient sharedWiFiClient] interface];
 id cf=((id(*)(id,SEL))objc_msgSend)(i,@selector(corewifi));
 for(int k=1;k<argc;k++){ SEL s=NSSelectorFromString([NSString stringWithUTF8String:argv[k]]);
  Method m=class_getInstanceMethod([cf class],s); if(!m){printf("=== %s: no method\n",argv[k]);continue;}
  const char*e=method_getTypeEncoding(m);
  if(e[0]=='@'){ id v=((id(*)(id,SEL))objc_msgSend)(cf,s); printf("=== %s (%s)\n%s\n",argv[k],class_getName([v class]),[[v description] UTF8String]);}
  else if(e[0]=='d'){ printf("=== %s = %g\n",argv[k],((double(*)(id,SEL))objc_msgSend)(cf,s));}
  else { printf("=== %s [%s] = %lld\n",argv[k],e,((long long(*)(id,SEL))objc_msgSend)(cf,s));}
 }}}
