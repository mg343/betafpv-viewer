# Other PCs in the house as the 5.8 GHz analog-FPV receiver (laptops/desktops/mini-PCs)

_web/repo research from 12/26, nothing bought or tested yet. short version in the README section "receiving the vtx with commodity radios"._


Research date 2026-12-26. Web research only; nothing tested on hardware here.

## Verdict
**Only one PC-internal path works today: a MediaTek MT7921 (`14c3:7961`, AMD RZ608 / "MT7921K") or MT7922 (`14c3:0616`, AMD RZ616) M.2 card.** You will find these cards in many 2021-2024 AMD laptops, AMD desktop boards and AMD mini-PCs. The PCIe path is waybeam-sdr's `mediatek/` kernel module, which gives 40/80 MS/s continuous on one chain. wsdr-studio is an AppImage that runs on it and includes the fpvDROID NTSC/PAL colour decoder. Realtek laptop cards (8822BE/8822CE/8821CE) can be reached over PCIe but have only **snapshot** IQ, so no video. Intel and Qualcomm cards have **no raw-IQ path**.

## Ranking: (likely in a typical home) x (works today)

| # | Card (PCI ID) | Where found | Raw-IQ today | Video feasible? |
|---|---|---|---|---|
| 1 | **MT7922 / AMD RZ616** `14c3:0616` | AMD Ryzen 6000-8000 laptops (ASUS ROG/TUF, Lenovo, Framework 16), many AMD mini-PCs, some AM5 boards | waybeam-sdr `mediatek/` module: 40 and 80 MS/s continuous, 160 MS/s gapped, 5150-6440 MHz. Tested on Framework 16. LO locked at 22 of 24 centres between 5790 and 5945 MHz. A 5806 MHz analog-video sync tip was seen. | **Yes, experimental.** One author, one or two cards tested. |
| 2 | **MT7921 / RZ608 / "MT7921K"** `14c3:7961` | 2021-22 AMD laptops (RZ608 launch), ASUS TUF Gaming A16 (a Notebookcheck listing shows MT7921), cheap mini-PCs (the author tested one with a Celeron J4125) | Same module. 40/80 MS/s continuous at 5 GHz. LO locked at all 24 centres from 5790 to 5945 MHz. m8n6/mt7921e-sdr is a second, independent 40 MS/s PCIe path that has shown live PAL video, but only on an RK3576 ARM board with a fixed 5860 MHz LO. | **Yes, experimental.** Cannot share a PC with an MT7922. |
| 3 | MT7902 (`14c3:7902`) | 2023-25 budget Intel/AMD laptops | None. Linux driver only arrived in Linux 7.1, inside the mt7921 driver family. | Not today. A plausible port target. |
| 4 | RTL8821CE `10ec:c821` | Very common in HP/Lenovo/Acer budget laptops, 2018-22 | devourer's LA capture is validated over PCIe (vfio-pci): one-shot, ~4096 samples (~200 µs), 8 ms MMIO readback | No. Snapshots only. |
| 5 | RTL8822BE `10ec:b822` / RTL8822CE `10ec:c822` | Common in HP/Lenovo/ASUS 2017-22 | devourer has PCIe bring-up (not benchmarked). LA capture over PCIe is not validated. waybeam's continuous C2H streaming firmware is USB-only. | No, not today. In principle portable: same core, and C2H packets use the PCIe RX ring. Nobody has done it. |
| 6 | RTL8852AE/BE/CE (Wi-Fi 6/6E) | 2021-25 laptops; Gigabyte B650M GAMING WIFI6E rev1.4 ships 8852CE | devourer has PCIe TX/RX for 8852BE/CE. No LA/IQ capture for 8852 is documented anywhere. | No. |
| 7 | Intel AX200/AX201/AX210/AX211/BE200 (`8086:*`) | The most common card in Intel laptops, NUCs and Chromebooks | None. PicoScenes gives CSI only. iwlwifi debug offers firmware coredumps, not samples. | No. |
| 8 | Qualcomm QCA6174 (`168c:003e`), WCN6855/QCNFA765 (`17cb:1103`) | Dell/Lenovo/Surface | ath10k gives spectral FFT bins only. In ath11k, QCA6390 has `spectral_fft_sz=0` (unsupported); WCN6855 shares that code family. | No. |
| - | Chromebook | Intel/Qualcomm/MediaTek (some MT7921s over SDIO) | Needs developer mode or a full Linux; SDIO is not supported by the module | Ignore. |

## 1. Identifying the card
- **Windows:** Device Manager → Network adapters → the Wi-Fi adapter → Properties → Details → "Hardware Ids". Or in PowerShell: `Get-PnpDevice -Class Net | ft FriendlyName,InstanceId`. Look for `PCI\VEN_14C3&DEV_0616` (MT7922), `VEN_14C3&DEV_7961` (MT7921), `VEN_14C3&DEV_7902`, `VEN_10EC&DEV_C821/B822/C822/8852/B852/C852`, `VEN_8086` (Intel), `VEN_168C`/`VEN_17CB` (Qualcomm). A name of "AMD RZ616/RZ608 Wi-Fi 6E" means MediaTek.
- **Linux live USB:** `lspci -nn | grep -i -E 'network|wireless'` and `lspci -k` (shows the kernel driver: mt7921e, rtw88_8822ce, iwlwifi, ...).

## 2. Trying it from a Linux live USB (nothing installed permanently)
1. **Secure Boot:** Turn it OFF in BIOS/UEFI. You can turn it back on afterwards. With Secure Boot on, Ubuntu lockdown rejects unsigned modules. Mtk79ICAP also notes that unsigned mt76 modules must be signed when lockdown is on.
2. Boot Ubuntu 24.04+/26.04 "Try Ubuntu". Use Ethernet or a phone USB tether for internet, because the Wi-Fi card is about to be taken over. Everything stays in RAM. If the RAM overlay is too small, use a USB stick with persistence.
3. `sudo apt install build-essential linux-headers-$(uname -r) git python3-numpy`. Then fetch mt76 driver source that matches `uname -r`: either Ubuntu kernel source, or the upstream `drivers/net/wireless/mediatek/mt76` at the same version. The repo ships a patch for Ubuntu 7.0 kernels (`driver/mt76-sdr-ubuntu-7.0.patch`). Build the NDS32 binutils with `tools/nds32-binutils.sh`.
4. `git clone https://github.com/snokvist/waybeam-sdr; cd waybeam-sdr/mediatek; tools/build.sh /path/to/mt76` (this builds `mt7921-common.ko`/`mt7921e.ko` only and installs nothing). Then run `sudo tools/sdr-up.sh`. Wi-Fi and Bluetooth go away and `/dev/mt7921_sdr` appears. Run `tools/sdr_check.py` to check.
5. Run the wsdr-studio AppImage (`chmod +x wsdr-studio-x86_64.AppImage; ./wsdr-studio-x86_64.AppImage --pid 0x0616` or `0x7961`). Tune near the drone channel, at 40 MS/s, with **manual gain** (the findings show the PHY AGC is poor). Click the analog-video marker to open the NTSC decoder (the fpvDROID code).
6. Run `sudo tools/sdr-down.sh` or reboot to restore everything.

Caveats:
- The register tables come from the author's die. There is a die-ID/crystal gate, and 2.4 GHz values matched only 211 of 459 on a second MT7922. Expect that another card may need its own tables (`tools/gen_tables.py`).
- At one point mt76 regulatory code refused 5845-5885 MHz. Pick a drone channel the module accepts (5806 MHz was seen working; 5855-5945 MHz streamed in later tests).
- The capture threads need real-time priority on a busy PC.
- wsdr-studio says its decoder is "not yet tried on a drone's transmitter in this app".

## 3. Getting the picture onto the Mac
- **Simplest:** Watch it on the PC's own screen. Or share the PC desktop to the Mac: GNOME Remote Desktop (RDP) to the Mac's "Windows App", or VNC/Screen Sharing over gigabit LAN. That adds roughly 50-150 ms. An iPhone pointed at the screen also works.
- **Better latency, more work:** Grab the wsdr-studio window and stream it with low latency: `ffmpeg -f x11grab ... -c:v libx264 -tune zerolatency -f mpegts udp://mac:1234`, then open it in VLC or ffplay on the Mac (~100 ms).
- **Raw IQ to the Mac:** 20 MS/s cs16 = 80 MB/s, which fits gigabit. 40 MS/s = 160 MB/s does not. There is no network IQ server for the MediaTek path (`wsdr_tcp` is 8812BU-only), so this would need SoapyRemote. wsdr-studio is also Linux x86-64 only. **Demodulating on the PC is the right split.** wsdr-studio binds only to 127.0.0.1:8073; an SSH tunnel gives the Mac the spectrum overview page, but not video.

## 4. Intel / Qualcomm (short)
- **Intel AX200/AX201/AX210/AX211/BE200:** No public or community raw-IQ path. PicoScenes = CSI per packet. iwlwifi debugfs = firmware coredumps. Dead end.
- **Qualcomm ath10k (QCA6174/QCA9377):** Spectral scan gives FFT bins only. ath11k on WCN6855/QCA6390: no spectral (FFT size 0). Dead end for video.

## Honest bottom line
- **AMD laptop, AMD mini-PC or AM5 desktop with an RZ616/RZ608 card:** One evening's experiment from an Ubuntu live USB with Secure Boot off has a real chance of working, though it is fragile and single-author.
- **Realtek budget laptops:** The radio has the right core, but no continuous PCIe capture exists. Porting waybeam's C2H firmware over devourer's vfio-pci PCIe transport is a weeks-long engineering project.
- **Intel, Qualcomm and Chromebooks:** Not usable.
- **If no MediaTek card is in the house:** A ~$15-25 RTL8812BU USB dongle (TP-Link Archer T3U Plus) on any Linux PC beats every internal card listed above except MediaTek.

## Sources
- waybeam-sdr: https://github.com/snokvist/waybeam-sdr ; mediatek/ README https://github.com/snokvist/waybeam-sdr/tree/main/mediatek ; FINDINGS https://raw.githubusercontent.com/snokvist/waybeam-sdr/main/mediatek/FINDINGS.md ; STATUS https://raw.githubusercontent.com/snokvist/waybeam-sdr/main/mediatek/STATUS.md ; notes/wide-tap.md, notes/cu-custom-code.md
- wsdr-studio: https://github.com/snokvist/wsdr-studio
- devourer (PCIe vfio, LA capture): https://github.com/OpenIPC/devourer ; https://raw.githubusercontent.com/OpenIPC/devourer/master/docs/la-capture.md
- m8n6/mt7921e-sdr: https://github.com/m8n6/mt7921e-sdr
- Mtk79ICAP (USB only, disables mt7921e): https://github.com/MtkWifiRev/Mtk79ICAP ; https://www.rtl-sdr.com/mtk79icap-another-mt7921-wi-fi-sdr-project-with-soapysdr-support-and-80-mhz-bandwidth/
- BirriaSDR (libusb, USB only): https://www.rtl-sdr.com/birriasdr-2-4-5-ghz-sdr-discovery-on-a-mass-produced-usb3-0-wi-fi-dongle/
- RZ608 = MT7921K: https://techpowerup.com/281999/amd-rz608-wi-fi-6e-wlan-module-real-debuts-on-ayaneo-handheld-consoles ; https://www.anandtech.com/show/16715/the-asus-rog-strix-g15-g513qy-review-amd-advantage/7
- TUF A16 MT7921 listing: https://www.notebookcheck.net/Asus-TUF-Gaming-A16-FA608.860973.0.html
- Gigabyte B650M GAMING WIFI6E rev1.4 RTL8852CE: https://www.gigabyte.com/Motherboard/B650M-GAMING-WIFI6E-rev-14/sp
- MT7902 Linux driver: https://phoronix.com/news/mediatek-mt7902-linux-patches ; https://www.cnx-software.com/2026/02/20/mediatek-mt7902-wireless-chipset-finally-gets-linux-drivers/
- rtw88 debugfs: https://sources.debian.org/src/linux/6.16.9-1/drivers/net/wireless/realtek/rtw88/debug.c
- PicoScenes (CSI): https://arxiv.org/abs/2010.10233v4
- iwlwifi debugging: https://wireless.docs.kernel.org/en/latest/en/users/drivers/iwlwifi/debugging.html
- ath11k spectral: https://git.zx2c4.com/linux-dev/log/drivers/net/wireless/ath/ath11k/spectral.c?showmsg=1
