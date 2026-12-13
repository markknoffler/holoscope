exec(open('hl.py').read(), globals())
ROOT = bpy.data.objects['AETHER-X7']
_cnt.update({'U': 40, 'J': 20})
rnd = random.Random(77)

# ================= FPGA =================
FP = asm('FPGA', 'VORTEX-V9 FPGA Vision Accelerator', 'electronic',
         'Adaptive-logic FPGA carrier running the real-time vision pipeline: stereo rectification, optical flow, CNN pre-processing and sensor fusion at <2 ms latency.',
         {'Device': 'Vortex V9-1800 (1.8 M LUT, 6,840 DSP)', 'Memory': '2× DDR4-3200 (8 GB) + 64 Mb QSPI', 'Transceivers': '16× 28 Gb/s', 'Camera I/O': '4× MIPI CSI-2 D-PHY',
          'Fabric clock': '600 MHz', 'Power': '9 W typ.', 'Mass': '42 g'}, None,
         extra={'sw': 'Vortex toolchain 2026.1 (HDL → bitstream); AXI4 DMA; Linux-visible PCIe Gen4 x4; HLS-generated optical-flow core'})
FP.parent = ROOT
fz = 7.45
board(FP, 'FPGA_PCB', (0, 0, fz), 7.4, 7.4, 0.18, 'FPGA PCB', '12-layer HDI, 7.4 × 7.4 cm, matched-length DDR4 routing, ENIG.', {'Layers': 12, 'Via': 'laser microvia', 'Finish': 'ENIG'}, seed=51, vias=160)
zt = fz + 0.09
bga(FP, (0, 0.2, zt), 3.2, 'Vortex V9-1800 FPGA', '1.8 M logic cell adaptive FPGA, 16 nm FinFET, 1,156-ball flip-chip BGA.', {'Logic': '1.8 M LUT', 'DSP': 6840, 'BRAM': '75 Mb', 'Package': 'FCBGA-1156', 'Core V': '0.85 V'},
    extra={'sw': 'Bitstream loaded from QSPI; partial reconfiguration over PCAP'}, h=0.25)
# decoupling array around FPGA
n = 0
for i in range(10):
    for side in range(4):
        t = -1.45 + i * 0.32
        pos = [(t, 2.15), (t, -1.75), (-1.95, 0.2 + t), (1.95, 0.2 + t)][side]
        passive(FP, (pos[0], pos[1], zt), 'C', 0 if side < 2 else 90, '100nF', size=(0.12, 0.06, 0.04)); n += 1
for k, (x, y) in enumerate([(-2.8, 2.8), (2.8, 2.8), (-2.8, -2.6), (2.8, -2.6)]):
    bga(FP, (x, y, zt), 0.95, 'DDR4 SDRAM', '4 Gb DDR4-3200 x16', {'Capacity': '4 Gb', 'Speed': '3200 MT/s'}, h=0.05, lid=False)
soic(FP, (-0.8, -2.9, zt), 0.8, 1.0, 4, 'QSPI flash MT25Q', '256 Mb configuration flash', {'Capacity': '256 Mb'})
soic(FP, (0.9, -2.9, zt), 0.8, 1.0, 4, 'Clock synth Si5341', 'Jitter-attenuating clock generator, 10 outputs', {'Jitter': '90 fs'})
for k in range(3):
    soic(FP, (-3.0 + k * 0.0, 0.2 - k * 0.0 + (k - 1) * 1.2 - 0.0, zt), 0.9, 1.1, 4, 'DC-DC controller LTM4700', 'Digital multiphase step-down µModule', {'Phases': 2})
for i in range(4):
    inductor(FP, (3.0, 1.3 - i * 0.9 - 0.0, zt), 0.85, '0.47uH')
for i in range(5):
    elcap(FP, (2.2 - i * 0.55, 3.3, zt), 0.22, 0.4, '47uF')
for i in range(4):
    connector(FP, (-1.5 + i * 1.0, 3.55, zt), (0.8, 0.45, 0.42), f'MIPI CSI-2 #{i+1}', '4-lane D-PHY, 22-pin FFC', {'Lanes': 4, 'Rate': '2.5 Gb/s/lane'}, role='white', opening=False)
header(FP, (-3.3, -3.3, zt), 5, 2, label='JTAG 2×5 header', rot=0)
header(FP, (3.35, 0.0, zt), 20, 1, label='GPIO bank A', rot=90)
connector(FP, (0.0, -3.75, zt), (3.0, 0.7, 0.45), 'FMC-LPC expansion', 'Low-pin-count mezzanine connector, 160-pin', {'Pins': 160}, role='dark_alu', opening=False)
for i in range(8):
    led(FP, (-3.2 + i * 0.35, 3.1, zt), ('led_green', 'led_cyan', 'led_pink', 'led_violet')[i % 4], 'User LED')
for i in range(20):
    transistor(FP, (-3.4, -2.0 + (i % 10) * 0.0 + 0.3 * (i // 10) - 0.0 + i * 0.0 - 0.0, zt), 'Level shifter FET', 0, sz=0.3) if False else None
for i in range(10):
    transistor(FP, (-3.4 + 0.0, -2.2 + i * 0.3 + 0.0, zt), 'Level shifter', 90, sz=0.28, desc='Dual N-channel level-shift FET')
for i in range(20):
    passive(FP, (-1.0 + (i % 10) * 0.4, -1.95 - (i // 10) * 0.25, zt), ('R', 'C')[i % 2], 0, ('50R', '10nF')[i % 2])

# ================= SENSORS =================
SN = asm('SENSOR_SUITE', 'Sensor Suite', 'sensor', 'Multi-modal perception payload: gimbal EO camera, 360° lidar, long-wave thermal, time-of-flight array, optical-flow and ultrasonic rangefinder, GNSS and magnetometer.',
         {'Modalities': 'EO, lidar, LWIR, ToF, ultrasonic, GNSS-RTK, mag', 'Fusion rate': '200 Hz (EKF3)', 'Sync': 'PTP-style 1 PPS hardware trigger'})

# --- gimbal camera ---
G = asm('GIMBAL_CAM', 'Stabilised Gimbal Camera', 'sensor', '3-axis brushless gimbal carrying a 1-inch 20 MP EO camera with 4K/60 video and a 24 mm f/2.0 lens.',
        {'Sensor': '1" CMOS 20 MP (BSI)', 'Video': '4K60 / 1080p240', 'Lens': '24 mm f/2.0, 8 elements in 6 groups', 'Stabilisation': '3-axis ±0.005°', 'Interface': 'MIPI CSI-2 + I²C'}, SN,
        extra={'sw': 'Gimbal firmware: 4 kHz cascaded PID + notch filters; ISP: HDR tone-mapping'})
gy, gz = 10.6, -1.6
p = P('Gimbal_Mount', G, 'Vibration-damped mount', 'mech', 'Anodised aluminium mount with four silicone damper balls.', {'Dampers': '4× silicone 40A', 'Isolation': '–32 dB @ 200 Hz'})
p.box((0, 7.9, -0.15), (4.4, 2.2, 0.35), 'dark_alu')
for sx in (-1, 1):
    for sy in (-1, 1):
        p.sph((sx * 1.5, 7.9 + sy * 0.7, -0.75), 0.42, 'rubber', 10)
p.box((0, 7.9, -1.3), (4.4, 2.2, 0.3), 'dark_alu')
p.done()
p = P('Gimbal_YawMotor', G, 'Yaw motor', 'electronic', 'Pancake brushless yaw motor with 14-bit magnetic encoder.', {'Torque': '0.12 N·m', 'Encoder': '14-bit magnetic'})
p.lathe((0, 8.3, -1.9), [(0.0, -0.45), (1.3, -0.45), (1.3, 0.45), (0.0, 0.45)], 'alu', 28)
p.lathe((0, 8.3, -1.9), [(1.0, 0.45), (1.3, 0.45), (1.3, 0.62), (1.0, 0.62)], 'violet', 28)
p.done()
p = P('Gimbal_RollArm', G, 'Roll arm', 'mech', 'CNC magnesium roll arm.', {'Material': 'AZ91D'})
p.box((0, 8.6, -2.6), (0.7, 0.7, 1.4), 'dark_alu'); p.box((0, 9.4, -3.1), (3.4, 0.5, 0.5), 'dark_alu'); p.box((-1.6, 10.0, -3.1), (0.5, 1.7, 0.5), 'dark_alu'); p.box((1.6, 10.0, -3.1), (0.5, 1.7, 0.5), 'dark_alu')
p.done()
for sx, nm in ((-1, 'Gimbal_PitchMotor'), (1, 'Gimbal_RollMotor')):
    p = P(nm, G, nm.replace('Gimbal_', '').replace('Motor', ' motor'), 'electronic', 'Hollow-shaft brushless gimbal motor, 12N14P, 0.06 N·m.', {'Torque': '0.06 N·m', 'Poles': '14'})
    p.cyl((sx * 1.95, 10.1, -3.1), 0.65, 0.5, 'alu', axis='x', seg=22); p.cyl((sx * 2.25, 10.1, -3.1), 0.35, 0.12, 'violet', axis='x', seg=16)
    p.done()
p = P('Camera_Body', G, 'Camera Body', 'electronic', 'Machined aluminium chassis housing the sensor board and ISP.', {'Material': '6061-T6', 'Mass': '92 g'})
p.box((0, gy, gz - 1.5), (3.2, 3.6, 3.0), 'dark_alu')
p.box((0, gy - 0.6, gz - 1.5 + 1.62), (2.8, 2.0, 0.1), 'chip')
for k in range(5):
    p.box((0, gy - 1.5 + k * 0.4, gz - 1.5 + 1.52), (3.0, 0.08, 0.06), 'alu')
p.done()
p = P('Lens_Barrel', G, 'Lens Barrel', 'mech', 'Lens housing with focus ring and aperture iris.', {'Elements': 8, 'Mount': 'Proprietary bayonet', 'Filter': 'M37 ND/CPL'})
p.lathe((0, gy + 1.8, gz - 1.5), [(0.95, -0.9), (1.35, -0.9), (1.35, 0.6), (1.1, 0.9), (0.95, 0.9)], 'alu', 30, axis='y')
for k in range(12):
    p.box((1.37 * math.cos(math.radians(30 * k)), gy + 1.8 + 0.1, gz - 1.5 + 1.37 * math.sin(math.radians(30 * k))), (0.08, 0.55, 0.14), 'dark_alu', (0, 0, 0)) if False else None
for k in range(24):
    a = math.radians(15 * k)
    p.box((1.36 * math.cos(a), gy + 1.8 - 0.3, gz - 1.5 + 1.36 * math.sin(a)), (0.1, 0.55, 0.12), 'rubber', (0, 0, 0)) if False else None
p.done()
p = P('Lens_Glass', G, 'Lens Elements', 'sensor', '8-element optical stack with nano-coated aspheric ED glass.', {'Elements': '8 / 6 groups', 'Coating': 'Nano multi-layer', 'Aperture': 'f/2.0 – f/16', 'FOV': '84°'})
for k, rr in enumerate((0.95, 0.85, 0.78, 0.7, 0.64, 0.55)):
    p.cyl((0, gy + 2.6 - k * 0.45, gz - 1.5), rr, 0.1, 'glass', axis='y', seg=28)
p.sph((0, gy + 2.7, gz - 1.5), 0.85, 'glass', 18, (1, 0.35, 1))
p.torus((0, gy + 2.0, gz - 1.5), 0.55, 0.04, 'led_violet', 24, 6, axis='y')
p.done()
board(G, 'CMOS_Board', (0, gy - 1.85, gz - 1.5), 2.8, 2.8, 0.12, 'CMOS Sensor Board', '1-inch BSI CMOS sensor with 20 MP, 12-bit ADC, rolling shutter 4 ms.', {'Sensor': '1" 20 MP BSI CMOS', 'ADC': '12 bit', 'Readout': '4 ms'}, holes=False, rot=(90, 0, 0), traces=True, seed=9, vias=30)
bga(G, (0, gy - 1.78, gz - 1.5), 1.1, 'IMX-class CMOS sensor', '1-inch 20 MP stacked BSI sensor', {'Format': '1 inch', 'Pixels': '20 MP', 'Pixel': '2.4 µm'}, lid=False, h=0.04)
p = P('Camera_Ribbon', G, 'Flex ribbon', 'electronic', '22-pin MIPI flex ribbon from camera to carrier', {'Lanes': 4})
for k in range(12):
    t = k / 11
    p.box((0, 8.6 + t * 1.6, -3.0 + 0.6 * math.sin(t * math.pi)), (1.6, 0.2, 0.03), 'led_pink')
p.done()

# --- lidar ---
LD = asm('LIDAR', 'SPIN-360 Lidar', 'sensor', 'Solid-state-assisted 360° scanning lidar: 32 laser/detector channels, 1550 nm, 160 m range.',
         {'Channels': 32, 'Wavelength': '1550 nm', 'Range': '160 m @ 10% reflectivity', 'Rate': '10–20 Hz, 1.2 M pts/s', 'FOV': '360° × 31°', 'Accuracy': '±2 cm', 'Class': '1 eye-safe'}, SN,
         extra={'sw': 'Point-cloud over UDP/PTP, ROS 2 driver, firmware 4.2 with dual-return filtering'})
lz = 8.9
p = P('Lidar_Base', LD, 'Lidar base & slip ring', 'mech', 'Fixed base with contactless slip ring and 12 V input.', {'Power': '9 W', 'Interface': '1000BASE-T1'})
p.lathe((0, 0, lz), [(0.0, 0), (2.7, 0), (2.7, 0.8), (2.3, 1.0), (0.0, 1.0)], 'dark_alu', 40)
p.torus((0, 0, lz + 1.0), 2.35, 0.05, 'led_violet', 40, 6)
p.done()
p = P('Lidar_Rotor', LD, 'Spinning optical head', 'sensor', 'Rotating head with 32 VCSEL emitters and 32 SPAD receivers behind a window.', {'Emitters': '32× 1550 nm', 'Detectors': '32× InGaAs SPAD', 'Spin': '1200 rpm'})
p.lathe((0, 0, lz + 1.0), [(0.0, 0), (2.4, 0), (2.4, 0.3), (2.0, 0.3), (2.0, 2.4), (0.0, 2.6)], 'alu', 40)
p.lathe((0, 0, lz + 1.4), [(2.0, 0), (2.5, 0), (2.5, 1.4), (2.0, 1.4)], 'glass', 40)
for k in range(32):
    a = math.radians(360 / 32 * k)
    z = lz + 1.65 + (k % 8) * 0.12
    p.box((2.1 * math.cos(a), 2.1 * math.sin(a), z), (0.22, 0.45, 0.1), 'led_violet' if k % 2 == 0 else 'chip', (0, 0, math.degrees(a)))
p.done()
board(LD, 'Lidar_PCB', (0, 0, lz + 1.9), 3.4, 3.4, 0.1, 'Lidar Driver PCB', 'Laser driver + TDC board, 6-layer.', {'Layers': 6, 'TDC': '10 ps res'}, holes=False, seed=17, vias=40)
bga(LD, (0, 0, lz + 2.0), 1.3, 'TDC + DSP ASIC', 'Time-to-digital converter and point-cloud DSP', {'Resolution': '10 ps', 'Throughput': '1.2 Mpts/s'}, h=0.06, lid=False)
for i in range(10):
    transistor(LD, (-1.4 + (i % 5) * 0.7, 1.2 - (i // 5) * 2.4, lz + 2.0), 'GaN driver', 0, sz=0.35, desc='eGaN laser-pulse driver FET')

# --- thermal camera ---
TH = asm('THERMAL', 'LWIR Thermal Camera', 'sensor', '640×512 uncooled VOx microbolometer, 8–14 µm, NETD < 40 mK.',
         {'Resolution': '640 × 512', 'Spectral band': '8–14 µm', 'NETD': '< 40 mK', 'Frame rate': '30 Hz', 'Lens': '13 mm f/1.0 germanium', 'Interface': 'MIPI CSI-2 / BT.656'}, SN,
         extra={'sw': 'NUC + AGC onboard; radiometric JPEG export'})
p = P('Thermal_Housing', TH, 'Thermal housing', 'mech', 'Magnesium alloy housing with shutter-flag assembly.', {'Material': 'AZ91D'})
p.box((-3.0, 7.4, -1.0), (2.6, 2.4, 2.4), 'dark_alu'); p.box((-3.0, 6.2, -1.0), (2.2, 0.1, 2.0), 'carbon')
p.done()
p = P('Thermal_Lens', TH, 'Germanium lens', 'sensor', 'Single-element aspheric germanium lens, DLC coated.', {'Material': 'Germanium', 'Coating': 'DLC / AR', 'Transmission': '> 92 %'})
p.lathe((-3.0, 8.9, -1.0), [(0, -0.35), (0.9, -0.35), (0.9, 0.5), (0.0, 0.25)], 'glass', 28, axis='y')
p.torus((-3.0, 8.65, -1.0), 1.0, 0.1, 'alu', 28, 6, axis='y')
p.done()
bga(TH, (-3.0, 6.3, -1.0), 1.0, 'VOx microbolometer FPA', '640×512 uncooled focal-plane array, 12 µm pitch', {'Pitch': '12 µm', 'Array': '640×512'}, lid=False, h=0.06)

# --- ToF array ---
TF = asm('TOF_ARRAY', 'ToF Proximity Array', 'sensor', 'Four multizone ToF sensors for 360° obstacle awareness at close range.',
         {'Range': '0.1–4 m', 'Zones': '8×8 per sensor', 'FOV': '63°', 'Rate': '30 Hz'}, SN, extra={'sw': 'I²C, 400 kHz; fused in EKF3 obstacle layer'})
for i, (x, y, rz) in enumerate([(6.9, 0.0, 0), (-6.9, 0.0, 180), (0.0, -6.9, 270)]):
    ca, sa = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    p = P(f'ToF_{i+1}', TF, f'ToF Sensor {i+1}', 'sensor', 'Multizone time-of-flight ranging module, 940 nm VCSEL.', {'Zones': '8×8', 'Range': '4 m', 'Wavelength': '940 nm'})
    p.box((x, y, 0.45), (0.9, 2.0, 0.9), 'plastic', (0, 0, rz)) if rz in (0, 180) else p.box((x, y, 0.45), (2.0, 0.9, 0.9), 'plastic')
    for s in (-1, 1):
        ox, oy = (ca * 0.5, sa * 0.5)
        p.cyl((x + ox + (0 if rz in (0, 180) else s * 0.5), y + oy + (s * 0.5 if rz in (0, 180) else 0), 0.45), 0.3, 0.15, 'glass', axis='x' if rz in (0, 180) else 'y', seg=14)
    p.done()
    if i == 0:
        pass

# --- optical flow + rangefinder (down-looking) ---
OF = asm('FLOW_RANGE', 'Optical-Flow & Rangefinder', 'sensor', 'Downward-facing global-shutter flow camera with 40 m laser rangefinder for GPS-denied hover.',
         {'Flow sensor': 'PMW3901-class, 400 fps', 'Range': '0.1–40 m laser', 'Noise': '0.05 px'}, SN)
p = P('Flow_Module', OF, 'Flow camera module', 'sensor', 'Global-shutter optical flow with 4.2 mm lens.', {'Fps': 400})
p.box((0, 5.2, -0.55), (2.2, 1.6, 0.8), 'plastic'); p.cyl((-0.5, 5.2, -1.05), 0.4, 0.3, 'glass', seg=14); p.cyl((0.5, 5.2, -1.05), 0.25, 0.2, 'led_red', seg=12)
p.done()
p = P('Ultrasonic_Pair', OF, 'Ultrasonic pair', 'sensor', '40 kHz ultrasonic transmitter / receiver pair for low-altitude landing.', {'Frequency': '40 kHz', 'Range': '0.2–5 m'})
p.box((0, -5.2, -0.4), (3.2, 1.6, 0.6), 'dark_alu')
for sx in (-1, 1):
    p.cyl((sx * 0.9, -5.2, -1.0), 0.65, 0.6, 'alu', seg=22); p.cyl((sx * 0.9, -5.2, -1.32), 0.5, 0.04, 'chip', seg=20)
p.done()

# --- GNSS + compass mast ---
GN = asm('GNSS_MAST', 'GNSS-RTK Mast', 'sensor', 'Dual-band multi-constellation RTK GNSS on a carbon mast, away from EMI, with a tri-axis magnetometer.',
         {'Bands': 'L1/L2/L5, E1/E5, B1/B2', 'Accuracy': '1 cm + 1 ppm (RTK)', 'Heading': 'dual-antenna capable', 'Update': '20 Hz'}, SN,
         extra={'sw': 'u-blox-style UBX protocol; NTRIP client on SBC'})
mx, my = -4.4, -4.4
p = P('Mast_Tube', GN, 'Carbon mast', 'mech', 'Pultruded 10 mm carbon tube with quick-release base.', {'Material': 'Carbon', 'Height': '70 mm'})
p.cyl((mx, my, 12.3), 0.5, 6.9, 'carbon', seg=14); p.cyl((mx, my, 8.95), 0.8, 0.4, 'alu', seg=12)
p.done()
p = P('GNSS_Patch', GN, 'Ceramic patch antenna', 'sensor', 'Quad-band stacked ceramic patch with 28 dB LNA and SAW filter.', {'Gain': '28 dB LNA', 'Axial ratio': '< 2 dB', 'Polarisation': 'RHCP'})
p.box((mx, my, 15.9), (3.2, 3.2, 0.7), 'ceramic'); p.box((mx, my, 16.28), (2.7, 2.7, 0.06), 'gold')
p.box((mx, my, 16.35), (0.9, 0.18, 0.02), 'chip'); p.box((mx, my, 16.35), (0.18, 0.9, 0.02), 'chip')
p.done()
board(GN, 'GNSS_Receiver_PCB', (mx, my, 15.3), 3.4, 3.4, 0.1, 'GNSS receiver PCB', 'GNSS RF front-end and receiver.', {'Layers': 4}, holes=False, seed=3, vias=10)
qfp(GN, (mx, my, 15.4), 1.2, 6, 'GNSS receiver ZED-X', 'Multi-band GNSS RTK receiver', {'Channels': 184})
soic(GN, (mx + 1.1, my - 0.8, 15.4), 0.5, 0.6, 3, 'LNA', 'Low-noise amplifier', {'NF': '0.7 dB'})

# --- telemetry radio + antennas ---
RF = asm('RADIO', 'Telemetry & Link Radio', 'electronic', 'Dual-radio link: 900 MHz long-range MAVLink radio plus 5.8 GHz video/data downlink and 5G sub-6 modem.',
         {'Radio 1': '900 MHz LoRa/FSK, 1 W', 'Radio 2': '5.8 GHz OFDM, 2 W', 'Modem': '5G NR sub-6', 'Range': '12 km LOS'}, None,
         extra={'sw': 'MAVLink 2 + custom frequency-hopping MAC, AES-256 link encryption'})
RF.parent = ROOT
board(RF, 'Radio_PCB', (0, -3.4, 3.35 + 4.2 - 4.2 + 0.0 - 2.0 if False else -0.0 + 0.9), 4.6, 2.4, 0.12, 'Radio PCB', 'RF board, Rogers 4350B laminate, 4 layers.', {'Laminate': 'Rogers 4350B'}, holes=False, seed=61, vias=30)
rz0 = 0.9 + 0.06
soic(RF, (-1.2, -3.4, rz0), 1.1, 1.3, 4, 'SX1262 LoRa transceiver', 'Sub-GHz LoRa/FSK transceiver', {'Sensitivity': '–148 dBm'})
bga(RF, (0.5, -3.4, rz0), 1.1, '5G modem X72', '5G NR sub-6 modem', {'Standard': '5G NR Rel-16'}, h=0.1)
for i in range(3):
    p = P(f'RF_Shield_{i+1}', RF, f'RF shield can {i+1}', 'mech', 'Tinplate EMI shield can.', {'Material': 'Nickel-silver'})
    p.box((-1.6 + i * 1.5, -2.8, rz0 + 0.2), (1.1, 0.8, 0.4), 'solder'); p.done()
for i in range(10):
    passive(RF, (-2.0 + i * 0.4, -4.0, rz0), 'C', 0, '2p2')
elcap(RF, (1.9, -3.4, rz0), 0.25, 0.4, '22uF')
connector(RF, (2.35, -3.4, rz0), (0.6, 0.6, 0.35), 'u.FL RF', 'Ultra-miniature RF coaxial connector', {'Impedance': '50 Ω'}, role='gold', opening=False)
for i, (ax, ay, lbl) in enumerate([(5.6, -5.2, '900 MHz'), (-5.6, -5.2, '5.8 GHz #1'), (6.4, 5.2, '5G MIMO #1'), (-6.4, 5.2, '5G MIMO #2')]):
    p = P(f'Antenna_{i+1}', RF, f'Antenna {i+1} · {lbl}', 'electronic', 'Vertical dipole whip with sleeved choke balun.', {'Band': lbl, 'Gain': '3 dBi', 'VSWR': '< 1.5'})
    p.cyl((ax, ay, 1.0), 0.22, 1.4, 'plastic', seg=10)
    p.cyl((ax, ay, 4.0), 0.1, 5.2, 'white', seg=8)
    p.sph((ax, ay, 6.7), 0.12, 'led_pink', 8)
    p.done()

# --- top strobe ---
p = P('Strobe_Ring', SN, 'Anti-collision strobe', 'electronic', 'ICAO-compliant anti-collision strobe ring (white/violet), 120 flashes/min.', {'Power': '8 W', 'Flash': '120 /min'})
p.torus((0, 0, 8.95), 6.6, 0.09, 'led_violet', 48, 6)
p.done()
print('fpga/sensors done', len(bpy.data.objects))
