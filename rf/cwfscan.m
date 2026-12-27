// cwfscan [channels comma list or "all"] [dwell_ms] [count] : uncached scan via CoreWiFi (private)
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <objc/message.h>
#import <dlfcn.h>
int main(int argc,char**argv){@autoreleasepool{
 setvbuf(stdout,NULL,_IOLBF,0);
 dlopen("/System/Library/PrivateFrameworks/CoreWiFi.framework/CoreWiFi",RTLD_NOW);
 id cf=[[NSClassFromString(@"CWFInterface") alloc] init]; ((void(*)(id,SEL))objc_msgSend)(cf,@selector(activate));
 int count = argc>3?atoi(argv[3]):1;
 for(int k=0;k<count;k++){
 id p=[[NSClassFromString(@"CWFScanParameters") alloc] init];
 [p setValue:@0 forKey:@"acceptableCacheAge"]; [p setValue:@0 forKey:@"maximumAge"]; [p setValue:@YES forKey:@"includeHiddenNetworks"];
 if(argc>2) [p setValue:@(atoi(argv[2])) forKey:@"dwellTime"];
 if(argc>1 && strcmp(argv[1],"all")){
   NSMutableArray *chs=[NSMutableArray array];
   for(NSString *s in [@(argv[1]) componentsSeparatedByString:@","]){ id c=[[NSClassFromString(@"CWFChannel") alloc] init];
     [c setValue:@(s.integerValue) forKey:@"channel"]; [c setValue:@(s.integerValue>14? (2|8):(2|8)) forKey:@"flags"]; [chs addObject:c]; }
   [p setValue:chs forKey:@"channels"];
 }
 NSError *e=nil; double t=[[NSDate date] timeIntervalSince1970];
 NSArray *r=((id(*)(id,SEL,id,NSError**))objc_msgSend)(cf,@selector(performScanWithParameters:error:),p,&e);
 double d=[[NSDate date] timeIntervalSince1970]-t;
 printf("%.3f scan %d: %lu results in %.2fs err=%s\n",t,k,(unsigned long)r.count,d,e?e.description.UTF8String:"none");
 NSMutableDictionary *byc=[NSMutableDictionary dictionary];
 for(id sr in r){ id ch=[sr valueForKey:@"channel"]; NSString *key=[ch description]; byc[key]=@([byc[key] intValue]+1); }
 printf("  channels: %s\n",[[[byc description] stringByReplacingOccurrencesOfString:@"\n" withString:@" "] UTF8String]);
 }
 ((void(*)(id,SEL))objc_msgSend)(cf,@selector(invalidate));
}}
