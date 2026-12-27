#!/bin/sh
# builds the wifi poking tools into rf/bin/ (macos, needs xcode command line tools)
# swiftc was broken on my machine (modulemap conflict) so its all objc
cd "$(dirname "$0")"; mkdir -p bin
CC="clang -O2 -fobjc-arc -framework Foundation"
$CC -framework CoreWLAN wifisense.m -o bin/wifisense
$CC -framework IOKit -lIOReport iorep.m -o bin/iorep
# small one-off explorers for the private CoreWiFi / CoreWLAN classes
for f in cwf dump cwfget; do $CC -framework CoreWLAN $f.m -o bin/$f; done
for f in cwf2 lqmprops sp cwfscan; do $CC $f.m -o bin/$f; done
$CC -framework CoreWLAN -lIOReport vtxsense.m -o bin/vtxsense
