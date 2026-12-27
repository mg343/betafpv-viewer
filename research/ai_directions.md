# ai directions: what's new, what's dead, what a $100 whoop + $25 sdr can actually add

web + repo reading 12/27. nothing touched (no drone, no serial, nothing in vtx/ msp/ rf/ run, no commits). every claim has a url. **guess** = mine, not sourced. "calc" = my arithmetic. "CSV" = the full NeurIPS 2026 accepted-paper dump (9,274 papers, titles + abstracts + openreview links) at https://github.com/milarobotlearningcourse/neurips2026-papers. I grepped it locally, so "N papers on X" claims come from that file.

## TL;DR

top 5, ranked by (interesting x feasible x we have an edge):

1. **the OSD is a free clean reference inside every noisy frame, and the 2 antennas give free Noise2Noise pairs → a real-data analog FPV denoiser + benchmark.** the only neural analog-FPV denoiser out there (LagLess, 14M params) is trained on synthetic UE5 noise only and asks for real recordings. nobody else has paired real FM-video noise. we do, for free
2. **"does a VLM / robot reward model survive an analog link?" stress test.** SOLE-R1 (NeurIPS 26) and Robometer-4B turn video into dense RL reward. VLM robustness benchmarks are image-only or synthetic. the CNR ladder (IQ noise injection) gives a clean dose-response curve nobody has: answer flip rate vs dB. a weekend, can be done hand-carrying the drone, no flight
3. **the whoop as a crash-proof real-world RL robot** (EARN-style "policy earns control" handover, MSP override with betaflight 2026.6's 300 ms fallback, reward from the FPV video). this is the real "robot benchmark" idea and the most interesting one. it is also the hardest. killers: no position state indoors, MSP override needs a wire (or an ELRS-from-computer hack), and you have to actually fly
4. **small codec-free FPV world-model set with true stick commands + 800 Hz gyro + crashes.** every 2026 drone world model (Aero-World, DuoWM, Skytopia, WorldVLN) uses poses or IMU recovered from video as the "action", never real sticks, and the Dec 2026 arrow-of-time paper shows codec artifacts let models cheat. analog has no codec. but it's tiny next to Sekai's 628 h of drone video. worth it only as a probe/eval set
5. **live VLM observer ("copilot") on the M4.** easy, ~0.2-1 s per answer locally, cloud live APIs are capped at 1 fps. fine as a narrator/alarm, useless as a pilot (link is ~27 ms glass to glass). low novelty, fun

**not worth it:** learned IQ demod / an RF foundation model from our captures (one boring signal, IQFM-type models already exist, a PLL gets most of the dB), real-time diffusion restoration on the phone (A100/H20-class numbers today), a VIO dataset (already settled in next_directions.md), and anything that sells this as "a big dataset".

**sources i couldn't get:** X/Twitter fully blocked (x.com → HTTP 402, nitter.net is down after X's cease-and-desist letters (24 Aug + 8 Sep 2026), xcancel → HTTP 451). the NeurIPS virtual site is JS-only. used instead: the NeurIPS accepted-papers CSV, a NeurIPS reading-list blog, the Hugging Face papers API (Dec 2026 listings), arXiv abs pages, GitHub.

---

## what's new in the last ~12 months (only the stuff that matters here)

### NeurIPS 2026 (Dec 2026, three sites: Sydney / Paris / Atlanta)
- the scale: 9,274 accepted (CSV, and https://www.fracturedplane.com/blog/2026/12/12/NeurIPS2026-Reading-List.html). **low-level drone control is basically absent**: a CSV grep for quadrotor / drone racing / agile flight / crazyflie / micro aerial vehicle in titles + abstracts gets ~0 relevant papers. the drone papers are all VLN, detection, geo-localization, or datasets. so "drones" at NeurIPS = aerial *perception and language*, not control
- **SOLE-R1**: a video-language reasoning model used as the *only* reward for online RL. it does per-timestep chain of thought → dense progress. 24 unseen tasks, zero-shot from random init, beats GPT-5 / Gemini-3-Pro as rewarders, and they say it's "markedly" more robust to reward hacking. motivation: "today's strongest models often fail under partial observability and distribution shift, enabling policies to exploit perceptual errors" https://openreview.net/forum?id=HvikTXllja
- **VLA-REPLICA**: a low-cost real-world VLA benchmark built from off-the-shelf parts, reproducible across labs https://openreview.net/forum?id=61KKW28Kgg. same spirit as "a $100 drone as a benchmark", but for arms
- **Learning Process Rewards via Visitation Matching**: a discriminator trained on successful vs failed trajectories → dense reward, provably leaves the optimal policy unchanged, real-robot finetuning https://openreview.net/forum?id=hKhu9x83el
- **Towards Reliable VLM Judges**: judges flip on "semantics-preserving presentation changes" and are "action-insensitive" https://openreview.net/forum?id=R0PFXXlrTV. analog noise is exactly a presentation change → supports TL;DR #2
- **WorldVLN**: an autoregressive world-action model for aerial VLN, Action-aware GRPO, +12% success, "transfers zero-shot to real drone deployment" https://openreview.net/forum?id=etFmM8ijdJ
- **SyncWorld** (oral): an action-conditioned world model that reads a short "visual calibration episode" (frames + actions covering every controllable DoF) in context, then simulates unseen setups zero-shot https://openreview.net/forum?id=lj7OHtUYX1. a whoop doing a roll/pitch/yaw/throttle sweep *is* a calibration episode
- **Why Latent Actions Fail**: latent action models learn "exogenous" background change instead of the agent's own action. learning in an endogenous-focused space fixes it https://openreview.net/forum?id=LWmFD8ITV8. guess: FPV is the best case for latent actions, since nearly all frame-to-frame change is ego-motion = the action
- **Sensorimotor World Models**: inverse-dynamics regularization stops JEPA collapse and keeps the controllable DoF https://openreview.net/forum?id=InDOasTozM
- **JEPAGeneralist**: big video world models generate offline "motion rewards" that teach a small JEPA predictor https://openreview.net/forum?id=E6rncT8Glg. **Masked Visual Actions**: actions expressed as a partly revealed trajectory in pixel space, 15 h of finetuning data https://openreview.net/forum?id=VHMcZoypoo
- **Harnessing Streaming Video in the Wild**: a harness for any VLM, per-second proactive decisions, 12 h memory, "sub-second latency" https://openreview.net/forum?id=SCGXHtv16L
- **Harnessing Image Diffusion Prior for Photo-Realistic Video Restoration** https://openreview.net/forum?id=conEYoQsmd. that's the only video-restoration paper in the CSV, and it's offline
- RF at NeurIPS is thin: **AmbientFM** (WiFi CSI foundation model, 9.2 M CSI samples, 439 days, 20 device types) https://openreview.net/forum?id=RxX10wg674, **EchMo** (radar segmentation directly from I/Q) https://openreview.net/forum?id=XjkYV50z9m, and cheap synthetic pretraining for radio maps (128 M samples, clean scaling law) https://openreview.net/forum?id=jYkYYLBmrd. no workshop on wireless or restoration
- workshops that fit: World Models in Physical AI, Robot Learning with World Models, the 8th Robot Learning Workshop ("Is Physical AI truly going zero-shot?"), Continual World Models, On-Device Intelligence, LIGHT (deployable small FMs) https://blog.neurips.cc/2026/08/10/announcing-the-neurips-2026-workshops/

### drones, last 12 months (arXiv / HF, mostly not NeurIPS)
- **Aero-World** (May 2026): a pretrained I2V diffusion transformer + LoRA, conditioned on IMU-like actions (translational accel + angular velocity). trained on UZH-FPV + TII racing. AeroBench: FVD 596 vs 1059 (AirScape), Flow-IMU correlation 0.44 vs 0.20 https://arxiv.org/abs/2605.19728
- **DuoWM** (Nov 2026): the action is a camera 6-DoF trajectory (flow), on Sekai-drone, -17% FVD vs Captain Safari https://arxiv.org/abs/2611.33779. **Captain Safari / Safari-FPV**: FPV clips from AirVuz + YouTube with verified camera trajectories https://arxiv.org/pdf/2511.22815. **Sekai** (NeurIPS 25 D&B): 628 h of drone (FPV/UAV) video inside 10,471 h https://papers.nips.cc/paper_files/paper/2025/hash/2368d4a3f24122b9f3779aaffa261719-Abstract-Datasets_and_Benchmarks_Track.html. **MotionScape**: a UAV world-model set with 6-DoF + captions (the abs page says 228 clips / 62.7 k frames, an earlier snippet said 30 h / 4.5 M frames, so the versions differ) https://arxiv.org/abs/2604.07991
- → **pattern: nobody conditions on real stick commands.** the actions are always poses/IMU recovered from video. HF dataset search for "betaflight" finds nothing. "fpv" finds UZH/TII mirrors and a military "FPV-Kamikaze" action set https://huggingface.co/datasets?search=fpv
- **RAPTOR** (v2 Apr 2026): one foundation policy for quadrotors, adapts zero-shot "within milliseconds", tested on 10 real quads from 32 g to 2.4 kg, reference ports for PX4/**Betaflight**/Crazyflie. but the inputs are position + orientation + linear velocity → needs external state (mocap) https://arxiv.org/abs/2509.11481, https://github.com/rl-tools/raptor
- **EARN** (Dec 11 2026): "online RL must earn control of the robot". authority moves from a classical controller to the policy by task outcome (up on success, down on failure). Spot doubles a tuned controller's speed in 75 laps. they also test a sim quadrotor https://huggingface.co/papers/2612.19296
- **HyperDrone** (Oct 2026): a batch quadrotor sim, "millions of FPS", has an **Apple Metal** backend, vision yaw policy → real Crazyflie fully onboard https://huggingface.co/papers/2610.28950
- event-camera Crazyflie: a 1.2 MB int8 policy on an STM32N6, 82% success over 3 arenas https://arxiv.org/abs/2610.37543. battery-aware RL on the 38 g Crazyflie Brushless: 20-lap race time 106.2 → 95.2 s https://arxiv.org/pdf/2609.37316
- **OpenFlyV2**: an onboard VLA, 12-waypoint chunks at 10 Hz on an Orin NX, 48% real success https://huggingface.co/papers/2610.39287. **Aero-VPA**: behaviour cloning failed 60/60 missions ("copycat" causal confusion), DAgger plateaued at 11-21% https://huggingface.co/papers/2611.04392. good reminder that drone imitation is hard even in sim
- **VLM as copilot** for UAV nav: Moondream 1.8B vs Llama 3.2 11B as an async advisor. latency makes the drone overshoot targets, but latency "is not the dominant bottleneck" in the hybrid design. 78.6% mission success, sim only https://arxiv.org/html/2609.26084
- **Betaflight 2026.06** added chirp System ID + an experimental Autotune https://blog.unmanned.tech/betaflight-2026-06-blackbox-chirp-tuning-course/. our FC runs 2026.6.0-alpha (README), so guess: the chirp sysid is probably in our build. MSP override in 2026.6+ falls back to the receiver 300 ms after MSP frames stop. 25-50 Hz is recommended, ARM stays on the real receiver https://betaflight.com/docs/wiki/guides/current/MSP-Companion-Computer-Control

### analog FPV + ML, last few months
- **LagLess FPV**: denoises analog snow / line jitter / colour bleed / dropouts, *and predicts the present frame* to hide latency, optionally from EdgeTX stick inputs. 14 M params, ~15 ms on an RTX 4070, 640x480. **trained on synthetic UE5 + simulated analog noise only, no real-world validation, author asks for real recordings.** 2 stars, CUDA examples only https://github.com/Jourdelune/lagless-fpv
- **fpv-dvr-enhancer**: in-browser, classical (MC temporal filter, bilateral, guided). reads a GPS minimap from the OSD https://github.com/Ledespana/fpv-dvr-enhancer
- **kepyur** shipped "record your flights, and let Kepyur repair the video" (#68) and the Quest version (#70) **today, 12/27** (gh api commits). fpvDROID v1.3.1 (12/26) added a desktop build incl. macOS. main-latest (12/27) has an IQ capture button (#217) (gh api releases). these apps move daily; ML is still absent from them (grep of the local vendor clones: only snowcatcher's PLAN mentions NNs, to say a Hailo can't help)
- analog decode on DJI Goggles 3 in software (research build, 12/08) https://github.com/AndriiShramko/shramko-analog-fpv-link
- dual use is the elephant: most analog-FPV ML demand is military (intercept + strike). e.g. the D·Vision receiver (cited in next_directions.md), and AI targeting coverage https://thedefensepost.com/2026/08/12/ukraine-ai-drone-target-detection/

### video restoration / streaming VLMs
- one-step streaming diffusion restoration: FlashVSR (CVPR 26) ~17 fps at 768x1408 on an A100 https://arxiv.org/abs/2510.12747. SwiftVR claims real-time 1080p on a consumer GPU https://arxiv.org/html/2606.09516v1. FastVR 1080p at 11 fps on an H20 https://arxiv.org/html/2609.36757v1. StreamST 1080p at 48 fps (Dec 9) https://huggingface.co/papers/2612.14373. VOVR (Dec 22) vision-only restoration, no T2V backbone https://huggingface.co/papers/2612.37737
- all of these target *mild* real-world degradations at HD. none target sub-threshold FM clicks/tearing at 480i. guess: generative restoration on a near-threshold analog feed would hallucinate scene content, which is bad for a pilot and fatal for a reward model
- small/fast: PocketDVDNet 648 K params, real time https://arxiv.org/html/2601.16780. Core ML SDXS-512 img2img at 22.7 fps on an M3 Ultra, ANE "unsuitable" for big models https://www.alphaxiv.org/abs/2605.16259.md. WWDC26: MetalFX neural denoise + TensorOps on M5/A19 Pro GPUs https://developer.apple.com/videos/play/wwdc2026/359/. (our M4 Pro has no M5 neural accelerators, guess from that session's wording)
- streaming VLMs: LLaVA-OneVision-2.5 does 30 fps streaming via *codec-based tokenization* (it uses the bitstream's coding costs to pick active blocks) https://huggingface.co/papers/2612.38897. **arrow-of-time paper (Dec 10): video/world models "secretly cheat with compression artifacts"** https://huggingface.co/papers/2612.17284. analog video has no bitstream, so it breaks both (OV2.5's trick has nothing to read, and AoT models can't cheat). see idea 4
- on-device latency: FastVLM TTFT = vision encode + prefill https://arxiv.org/pdf/2412.13303. a stateful streaming scheduler on an M4 Max gets every first token under 1 s (−76% p95 vs GPU-only) https://arxiv.org/abs/2610.35309. Gemini Live / robotics streaming: video input is **1 fps**, and frames alone don't trigger a turn https://ai.google.dev/gemini-api/docs/robotics-streaming

### reward models
- **Robometer-4B** (Qwen3-VL-4B, RBM-1M): per-frame progress + success + preference, in LeRobot, zero-shot https://github.com/robometer/robometer, https://huggingface.co/docs/lerobot/robometer. RoboProgress (Dec 2026) https://arxiv.org/pdf/2612.10013. survey of progress reward models https://arxiv.org/pdf/2607.21655. RoboReward "often predicts success too early" https://rasc.usc.edu/blog/toward-self-improving-robots-via-learned-progress-signals/
- all of these are manipulation-trained. **i found no VLM-as-reward work for quadrotor flight** (search came up empty: OpenVLN uses rule rewards, VLM-AR3L/MARVL are manipulation/gym) https://arxiv.org/pdf/2511.06182v2, https://arxiv.org/abs/2607.00483, https://arxiv.org/html/2602.15872

### RF foundation models
- IQFM (raw-IQ contrastive, MIMO OTA) https://arxiv.org/pdf/2506.06718, multimodal wireless FMs (masked IQ modelling transfers) https://arxiv.org/abs/2511.15162, LatentWave (JEPA on spectrograms) https://arxiv.org/pdf/2606.06373, Radio-FM https://arxiv.org/pdf/2608.05793, early-exit IQFM https://arxiv.org/html/2606.29640v1, survey https://arxiv.org/pdf/2609.04707
- **learned demod for analog FM video: still nothing found** (same as next_directions.md). the closest are FM speech https://arxiv.org/pdf/1704.02046 and OFDM neural receivers https://arxiv.org/abs/2602.20361

---

## idea by idea

### 1. real-data analog FPV denoiser: OSD oracle + dual-antenna Noise2Noise ★ best
**the trick (two free supervision signals nobody uses):**
- **OSD = known clean pixels inside the noisy picture.** the AT7456E inserts the glyphs into CVBS *before* the VTX, so they go through the same FM channel as the scene. the glyph bitmaps are public `.mcm` files https://github.com/betaflight/betaflight-configurator/tree/master/resources/osd/2, and the grid is a fixed 30x13 (README). so each frame carries ~10-20 cells (vbat, timer, throttle, LQ, craft name, crosshair) where you know the exact clean target. uses: per-frame PSNR without a reference, a supervised loss on those cells, and a check that the denoiser doesn't smear text (the thing pilots care about). the black/white glyph levels also pin the luma scale per frame. guess: the OSD covers <5% of pixels and is high-contrast/binary, so it's a *calibration* signal, not enough to train on alone
- **two coherent antennas = two noisy copies of the same frame.** demod path A and path B *separately* → same scene, same camera, same VTX, noise from two different front-ends. Noise2Noise only needs independent zero-mean noise across the pair https://commit-web.commit.tu-berlin.de/en/book/rfi/chapter/ch23/section/s02. this works on *live real* captures at any distance, unlike IQ injection, which only works when you start from a strong recording. near threshold the FM clicks come from each path's own noise, so they should be largely independent (guess). what breaks independence: multipath/fading is common to both (same delayed copy), interference (wifi on ch132) hits both, and the shared LO phase noise (waybeam: shared LO). test: correlation of the (A − B) residual vs the (A + B) content. i found no paper doing N2N from 2 receivers (search empty)
- plus the IQ noise injection from next_directions.md (perfect pairs, known CNR)

**who did it:** LagLess (synthetic only, unvalidated). kepyur Enhance (classical, measured 0.2-8.1 dB, local `rx/vendor/kepyur/docs/DEVELOPMENT.md`). TAPE/VHS restoration (wrong noise). fpv-dvr-enhancer (classical).
**what kills it:** (a) a small model doesn't beat kepyur Enhance by >1-2 dB → no point. (b) the A/B noise turns out correlated (the shared-LO / multipath term dominates) → N2N learns to keep the ghosts. (c) a generative prior hallucinates → wrong. stick to a regressive (non-generative) denoiser.
**our edge:** real paired FM-video noise in three flavours (injected / dual-path / OSD) — I found none of that published. a concrete partner: hand LagLess a real eval set.
**runs where:** a 0.6-2.5 M param 5-frame denoiser at 640x480 gray on the M4 GPU via MLX is plausible real time (guess, from PocketDVDNet "real-time"). phone = offline only (thermal, next_directions.md risk 4). skip diffusion here: the fastest one-step VR is still 11-48 fps at 1080p on data-centre GPUs (FastVR, StreamST).
**verdict: do it.** small audience (3 app authors + LagLess + hobbyists) but real novelty and nearly free once the dongle works.

### 2. analog-link robustness of VLM judges / robot reward models ★ cheap + timely
**why now:** SOLE-R1 and Robometer make "video → reward" the hot thing. SOLE-R1's own motivation is that rewarders get exploited through *perceptual errors*. "Towards Reliable VLM Judges" shows judges flip on presentation changes. cheap real-world robots (VLA-REPLICA-style) will use cheap cameras and cheap links. nobody has measured reward-model error vs a *physical, calibrated* degradation knob.
**what exists:** VLM-RobustBench, 49 image corruptions, "visual severity is a weak predictor of difficulty" https://arxiv.org/abs/2603.06148. DIQ-H, temporal degradations, synthetic https://arxiv.org/pdf/2512.03992. MVTamperBench, tampering https://arxiv.org/html/2412.19794v1. none use RF-physical noise with a dB axis.
**setup:** carry the drone by hand (tethered on usb, no flight, VTX on usb power: heat rule, ≤3-5 min sessions, fan) through scripted "tasks": approach the red mug, pass through a doorway, look under the table. record IQ. inject noise at CNR 25→0 dB. demod. run (a) FastVLM / Qwen-VL via MLX on yes/no + "describe" questions, (b) Robometer-4B progress on the task text. metrics: answer flip rate vs CNR, progress-curve monotonicity vs CNR, and the **reward-hacking probe**: does progress go *up* when the picture breaks up (sparklies read as "closer")? also run it on our denoiser output (idea 1) → "does denoising fix the reward?"
**what kills it:** if the curves are boring (everything is fine above the FM threshold ~9-10 dB and garbage below) there's no paper, just a plot. guess: the interesting band is 6-12 dB, where the picture is watchable to humans but tearing/clicks flip VLMs.
**our edge:** the dB-calibrated knob (IQ injection) is unique and cheap. we don't need to fly.
**verdict: do it, a weekend.** it doubles as a quality metric for idea 1.

### 3. the whoop as a real-world RL / benchmark robot — most interesting, hardest
**the case for:** a 65 mm whoop is about the most crash-tolerant flying robot there is (ducted props, ~20 g, guess for the Air65 weight). real-world RL papers keep stressing that crashes are the cost (EARN: "crashes damage hardware and learning is slow"). old precedent: "learning to fly by crashing", 11.5 k crashes with a cheap drone https://arxiv.org/abs/1704.05588 (2017, url from memory). there's no small-quad equivalent of VLA-REPLICA, and NeurIPS 26 had ~0 low-level drone-control papers (CSV) → empty niche.
**the plumbing (all needs checking on our build):** MSP override substitutes channels 1-4 from a computer at 25-50 Hz, ARM stays on the real receiver, 2026.6 falls back after 300 ms (betaflight doc above). **but MSP needs USB/UART = a wire = no flight.** wireless options: (a) a CRSF-from-computer path through an ELRS TX module (experimental project, needs firmware + DIP mode) https://github.com/kaack/elrs-joystick-control. (b) guess: ELRS MSP passthrough over the RC link, not verified. state: no mocap, no position → RAPTOR (needs position/velocity) is out. options: rate-level tasks only (e.g. "hold attitude / hover via the video"), or the *video itself* as state + a VLM/progress reward (SOLE-R1-style) + EARN-style authority handover from the human pilot.
**task ideas, from easy to hard (guesses):** "keep the target centered" (yaw only, reward = object-box offset from a detector on the FPV video), "approach the mug and stop", "gate pass" with a printed gate.
**what kills it:** (a) closed-loop latency: RF video ~27 ms + inference + ELRS uplink → fine for yaw/centering at 10-50 Hz, not for agile flight (guess). (b) indoor safety/legality: a 25 mW VTX on R1 needs a ham license (next_directions.md §10), and so does flying it. (c) the user's goal is "not flying fpv, just want the video" (README line 3), so this is scope creep. (d) bench heat: flying on battery fixes it, a tether doesn't.
**our edge:** the whole receive chain at 27 ms on a Mac, the blackbox (800 Hz gyro, RC, setpoint), chirp sysid in 2026.6 → a per-airframe dynamics model for HyperDrone (has a Metal backend) → sim-to-real on the exact whoop. that loop (sysid → sim → real with video reward) on a $100 whoop is, as far as i found, not published.
**verdict: the best "research" idea, and ~3-5 weekends, not 1.** do 1+2 first. their outputs (a clean feed, a known reward-robustness curve) are prerequisites anyway.

### 4. FPV world model data: sticks + gyro + codec-free video
**what exists:** Sekai (628 h drone), Safari-FPV (AirVuz/YouTube), MotionScape, UZH-FPV, TII. Aero-World conditions on IMU, DuoWM on camera trajectories. sim human-pilot sticks: Pfeiffer & Scaramuzza 21 pilots, sticks + 60 fps FPV + eye tracking https://arxiv.org/pdf/2103.04672. TII has human-piloted commands + video https://arxiv.org/html/2311.02667v2. LagLess maps sticks → camera rotation with an MLP.
**contrarian take:** in acro mode stick → commanded body rate is a deterministic rate curve (the `rates` in our CLI dump), and gyro ≈ achieved rate. so "stick actions" give almost nothing over IMU-from-video... *except* where commanded ≠ achieved: **crashes, wall contact, prop strikes, prop wash, motor saturation, battery sag.** that's the regime world models are worst at and datasets lack (guess, but Aero-World/DuoWM are all trained on clean flight). a whoop bumping into furniture is exactly that data.
**the codec-free angle:** the AoT paper shows codec shortcuts. analog-demodulated frames saved losslessly have *no codec history*. a codec-free FPV eval clip set is cheap and novel-ish. our noise is physical, not a codec (it's symmetric in time, guess), so it can't leak the arrow of time.
**what kills it:** scale. we might make 1-5 h. Sekai has 628 h. a world-model person would only use ours as an *eval/probe* set ("does your model get contact dynamics / sticks right"). you need to fly. sync video↔blackbox needs the OSD trick (next_directions.md 2.4).
**hobbyist edge:** real commanded-vs-achieved + crashes + codec-free, all from one $100 robot. a SyncWorld-style "calibration episode" (one roll/pitch/yaw/throttle sweep) is a 10 s recording.
**verdict: only as an eval set (~1 h, ~100 crashes, documented sticks + gyro + OSD sync).** don't train a world model yourself on the M4 for this. a gyro-probe test of latent actions is the cheap science version (starter C).

### 5. live VLM copilot on the feed
**latency budget (calc + sources):** video ~27 ms (snowcatcher) | small VLM on Apple silicon ~0.2-1 s to first token (CrossInfer: <1 s every query on an M4 Max, ~121 ms vision + ~100 ms prefill per the search snippet) | cloud Live APIs: 1 fps in, plus network. a pilot reacting in ~200 ms (guess) means a VLM can't be in the control loop. it can call out "battery 3.4 V" (but OSD OCR does that without ML), "you passed the door", "lost the target".
**who did it:** the VLM-copilot sim paper (Moondream/Llama), Streaming Harness (NeurIPS), vlmrun drone demos.
**kills it:** novelty ≈ 0. noise robustness is the only open question, and that's idea 2.
**verdict: a toy, a 2-hour demo once idea 2's harness exists.** worth it only as a demo for the goggles (phone TTS), not research.

### 6. RF foundation model / learning from IQ — not worth it
- our IQ = one analog FM video signal + ambient 5 GHz wifi. a foundation model wants diversity (IQFM/Radio-FM use many signal classes). capturing *other people's* wifi as a corpus is a privacy/legal grey zone (guess, ECPA-type, unverified)
- learned demod: 40 MS/s x even 1 k MAC/sample = 40 GMAC/s (calc, next_directions.md). the gain is only near threshold, where a PLL takes 2-4 dB classically
- one niche left: **self-labeled no-reference quality**. the receiver measures CNR per capture → a free label → train a tiny blind-IQA model "dB from pixels" for DVR footage with no IQ. cute, tiny audience. skip unless idea 1 needs it as a metric

### 7. "endless data from the antennas" — which self-supervised objectives are useful
ranked (guesses on usefulness, sources for the techniques):
1. **dual-path Noise2Noise** on demodulated fields (idea 1)
2. **OSD-cell supervision + OSD OCR as free labels** (vbat/throttle/timer per frame → telemetry↔video alignment, and a text-fidelity metric)
3. **CNR → quality regression** (above)
4. **video ↔ gyro contrastive / regression** (needs MSP or blackbox at the same time). an old idea (head IMU as video supervision https://arxiv.org/abs/2110.01680, "learning to see by moving" https://arxiv.org/pdf/1505.01596), basically Gyroflow's sync learned. useful as an *evaluation probe* for latent-action models, not as pretraining
5. masked IQ modelling: low value (one signal class)

the honest limit: "endless" is only endless while the drone is powered, and on usb power it cooks in minutes (memory note 12/26, 69 C). the corpus is bounded by heat and battery, not antennas.

---

## 3 weekend starter projects

### A. "OSD oracle + two-path noise check" (no flight, ~1 weekend)
1. one strong capture + a ladder (hand-moved 1/3/10 m, or IQ injection) with `--path-b`. short sessions, fan, never raise VTX power
2. demod A and B separately with `rx/fmvideo.py` (offline, our own decoder)
3. render betaflight `default.mcm` → find the 30x13 grid → per-cell PSNR vs glyph, per frame
4. compute corr(A−B residual, A+B) and the residual's spatial/temporal autocorrelation per CNR. pass = residual looks independent below ~12 dB → N2N is on
5. stretch: train a ~0.6 M param 5-field denoiser in MLX with N2N + OSD-cell L1, compare against kepyur Enhance on the same clips (PSNR on OSD cells + injected-pair PSNR)
- deliverable: one plot (OSD-cell PSNR vs measured CNR, raw/Enhance/ours) + the clip set. send real clips to LagLess (issue on their repo)

### B. "does the reward survive the link?" (no flight, ~1 weekend)
1. 6-10 hand-carried scripted clips (approach/stop/turn, ~20 s each, tethered, ≤3 min VTX on per session)
2. IQ-inject to CNR {25, 18, 14, 12, 10, 8, 6} dB → demod → mp4 *and* lossless PNG
3. MLX: FastVLM or a small Qwen-VL, 10 fixed yes/no questions per clip. Robometer-4B (LeRobot) progress per frame on the task text
4. plot flip rate + progress Spearman-vs-time per CNR. look for "progress goes up when the picture breaks" (= hackable)
5. rerun on start A's denoised frames
- deliverable: dose-response curves. if there's a clean knee, it's a workshop-sized note ("reward models under physical RF degradation")

### C. "gyro probe for FPV latent actions" (no flight needed for v0, ~1 weekend)
1. hand-carried clips (as B) while logging MSP ATTITUDE/RAW_IMU at ~100 Hz over the same usb tether (existing `msp/` tools: *outside this research task*, run them later on purpose), with sync from an OSD-visible event (e.g. a sharp tap/twist that shows in both)
2. train a tiny latent action model (frame t, t+1 → z) on our clips + a slice of public FPV (UZH-FPV mirror on HF https://huggingface.co/datasets/huseyincavus/uzh-fpv-drone-racing-benchmark)
3. linear-probe z → gyro rates. compare raw pixels vs a DINO-feature space ("Why Latent Actions Fail" predicts the feature space wins). then add analog noise at CNR x and watch the probe R² fall
- deliverable: "how much of FPV ego-motion does a LAM recover, and how fast does analog noise destroy it". a small, real, novel-ish data point for the latent-action crowd. v1 (if flying happens): add blackbox sticks and crash segments

---

## sources i could / couldn't access
- **couldn't:** X/Twitter (x.com 402. nitter.net shows only the maintainer's 10 Oct 2026 note about X's cease-and-desist letters. xcancel 451). `site:x.com` searches returned no x.com results. NeurIPS virtual pages are JS-only. i didn't open OpenReview pages directly: the abstracts come from the CSV. some arXiv IDs are only known via search snippets (marked where the numbers came from a snippet)
- **could:** the NeurIPS 2026 CSV (all 9,274 abstracts), the NeurIPS workshop blog, Glen Berseth's reading list, arXiv abs pages, the HF papers API (Dec 2026 entries), the HF datasets API, GitHub (gh api) for kepyur/fpvDROID/LagLess/RAPTOR, the betaflight docs
- not checked: weights/licences of Robometer and LagLess on mac, the SOLE-R1 code release, whether ELRS can carry MSP override wirelessly on our receiver
