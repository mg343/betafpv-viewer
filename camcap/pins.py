# list the analog/timer functions of some pins from ST's open pin data xml (STM32_open_pin_data repo, mcu/*.xml)
#   python3 pins.py "STM32G473C(B-C-E)Ux.xml" PA9,PA10,PB2,PA8,PA1
import sys, re, xml.etree.ElementTree as ET

SIG = r"(ADC|COMP|OPAMP|DAC|TIM)"  # only care about these

tag = lambda e: e.tag.split("}")[1]
for f in sys.argv[1:-1]:
    r = ET.parse(f).getroot()
    pins = {}
    for p in r:
        if tag(p) != "Pin": continue
        nm = p.get("Name").split("-")[0].split(" ")[0]  # "PA9 (PA9/...)" -> PA9
        pins[nm] = [s.get("Name") for s in p if tag(s) == "Signal"]
    print("==", f, r.get("Package"))
    for want in sys.argv[-1].split(","):
        s = pins.get(want)
        if s is None: print(want, "NOT IN PACKAGE"); continue
        print(want, " ".join(x for x in s if re.match(SIG, x)))
