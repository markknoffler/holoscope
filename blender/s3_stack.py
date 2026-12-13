exec(open('hl.py').read(), globals())
ROOT = bpy.data.objects['AETHER-X7']
rnd = random.Random(11)

# ================= POWER =================
PW = asm('ASM_Power', 'Power System', 'electronic', '6S 22 Ah solid-state pack, BMS and 4-rail power distribution board with hot-swap and current telemetry.',
         {'Pack': '6S2P 21700, 22.2 V nominal', 'Capacity': '10.0 Ah / 222 Wh', 'Max discharge': '120 A burst', 'Rails': '25.2 V / 12 V / 5.1 V / 3.3 V'})
BT = asm('BATTERY', 'Battery Pack', 'electronic', 'Cell stack with nickel interconnects, BMS and smart-gauge.',
         {'Chemistry': 'Li-ion NMC 21700', 'Cells': '12x 5000 mAh (6S2P)', 'Mass': '860 g', 'Energy density': '258 Wh/kg'}, PW)
bt_z = [-1.55, -3.8]
p = P('BatteryCells', BT, 'Cell Array 6S2P', 'electronic', '12 cylindrical 21700 cells, spot-welded 0.15 mm nickel busbars.',
      {'Cells': '12x 21700 NMC', 'Per-cell': '5.0 Ah / 3.6 V', 'Busbar': '0.15 mm Ni', 'Max pulse': '10 C'})
for layer, z in enumerate(bt_z):
    for i in range(6):
        x = (i - 2.5) * 2.1
        p.cyl((x, 0.0, z), 1.0, 6.8, 'violet' if layer else 'alu', axis='y', seg=18)
        p.cyl((x, 3.45, z), 0.75, 0.1, 'gold', axis='y', seg=10)
        p.cyl((x, -3.45, z), 0.6, 0.1, 'solder', axis='y', seg=10)
p.done()
p = P('BatteryBusbars', BT, 'Nickel busbars', 'electronic', 'Laser-welded nickel interconnect strips on both ends of the pack.', {'Material': 'Nickel 200, 0.15 mm'})
for i in range(5):
    for z in bt_z:
        p.box(((i - 2) * 2.1, 3.55, z), (1.1, 0.06, 0.6), 'solder'); p.box(((i - 2) * 2.1 + 1.05, -3.55, z), (1.1, 0.06, 0.6), 'solder')
p.done()
p = P('BatteryCasing', BT, 'Pack casing', 'mech', 'Impact-resistant PETG shrink sleeve with vent windows and cradle rails.', {'Material': 'Flame-retardant PETG'})
p.box((0, 0, -2.7), (13.2, 7.4, 4.9), 'glass')
for sx in (-1, 1):
    p.box((sx * 6.8, 0, -2.7), (0.2, 7.6, 3.5), 'dark_alu')
p.done()
board(BT, 'BMS_Board', (0, -4.2, -2.7), 11.0, 0.9, 0.12, 'BMS Board', '6S battery management with cell balancing and fuel gauge.', {'Cells': '6S', 'Balance': '120 mA passive', 'Protection': 'OVP/UVP/OCP/SC/OTP'}, holes=False, rot=(90, 0, 0), traces=True, seed=3, vias=12)
bms = asm('BMS_ICs', 'BMS Components', 'electronic', 'Fuel gauge, balancing MOSFETs and supervisor.', {}, BT)
for i in range(6):
    transistor(bms, ((i - 2.5) * 1.5, -4.28, -2.7 + 0.1), 'Balance FET', rot=0, sz=0.4, desc='Cell balancing MOSFET')
for i in range(8):
    passive(bms, ((i - 3.5) * 1.3, -4.28, -2.4), 'R', 0, '100R')
p = P('XT60', BT, 'XT60 power connector', 'electronic', 'Gold-plated 60 A bullet connector, 3.5 mm.', {'Rating': '60 A cont.', 'Contacts': 'Au over Cu'})
p.box((0, -5.5, -2.7), (1.6, 1.0, 1.6), 'led_red'); p.cyl((-0.4, -6.0, -2.7), 0.28, 0.5, 'gold', axis='y', seg=10); p.cyl((0.4, -6.0, -2.7), 0.28, 0.5, 'gold', axis='y', seg=10)
p.done()
p = P('BalanceLead', BT, 'Balance lead JST-XH', 'electronic', '7-pin balance connector with 28 AWG leads', {'Pins': 7})
for k in range(7):
    p.cyl((k * 0.3 - 0.9, -4.8, -3.6), 0.07, 1.6, ('led_red', 'plastic', 'gold', 'solder', 'copper', 'led_green', 'chip')[k], axis='y', seg=6)
p.box((0, -5.8, -3.6), (2.2, 0.5, 0.5), 'white'); p.done()

# PDB
PD = asm('PDB', 'Power Distribution Board', 'electronic', 'Hot-swap power distribution: 4 ESC feeds, 12 V/5.1 V/3.3 V regulators, 200 A Hall current sensor.',
         {'Input': '25.2 V (6S)', 'Outputs': '4x 60 A ESC, 12 V 8 A, 5.1 V 10 A, 3.3 V 3 A', 'Current sense': '200 A Hall', 'Mass': '34 g'}, PW,
         extra={'sw': 'I²C telemetry (PMBus-style), 100 Hz'})
pz = 1.2
board(PD, 'PDB_PCB', (0, 0, pz), 7.4, 7.4, 0.2, 'PDB PCB', '6-layer 4 oz copper power board, ENIG, 7.4 × 7.4 cm.', {'Layers': 6, 'Copper': '4 oz', 'Finish': 'ENIG'}, seed=21, vias=90)
zt = pz + 0.1
p = P('PDB_CopperPour', PD, 'Copper pour & bus', 'electronic', 'Exposed 4 oz copper bus bars distributing pack voltage to ESC pads.', {'Copper': '4 oz'})
p.box((0, 0, zt + 0.03), (5.6, 1.0, 0.06), 'copper'); p.box((0, 0, zt + 0.03), (1.0, 5.6, 0.06), 'copper')
for sx in (-1, 1):
    for sy in (-1, 1):
        p.cyl((sx * 3.0, sy * 3.0, zt + 0.06), 0.55, 0.1, 'gold', seg=18)
p.done()
for i, (sx, sy) in enumerate([(-2.0, 1.8), (2.0, 1.8), (-2.0, -1.8), (2.0, -1.8)]):
    elcap(PD, (sx, sy, zt), 0.65, 1.4, '1500uF 35V', 'Bulk capacitor')
for i in range(4):
    inductor(PD, (-2.8 + i * 1.8, -3.0, zt), 1.0, '4.7uH')
for i in range(8):
    transistor(PD, (-2.8 + i * 0.8, 3.0, zt), 'Hot-swap FET', 0, sz=0.6, desc='Hot-swap / reverse-protection MOSFET 80 V')
soic(PD, (-2.5, 2.0, zt), 0.9, 1.2, 4, 'Buck 12V TPS54560', '5 A 60 V synchronous buck converter', {'Fsw': '500 kHz'})
soic(PD, (-2.5, 0.0, zt), 0.9, 1.2, 4, 'Hall sensor ACS770', '200 A Hall-effect current sensor', {'Range': '±200 A', 'Sensitivity': '10 mV/A'})
soic(PD, (2.5, 0.0, zt), 0.9, 1.2, 4, 'LDO 3V3 TPS7A47', '1 A ultra-low-noise LDO', {'Noise': '4.7 µVrms'})
for i in range(14):
    passive(PD, (-3.0 + (i % 7) * 0.9, -1.8 + (i // 7) * 0.5, zt), 'C' if i % 2 else 'R', 0, '1uF' if i % 2 else '4k7')
for i in range(5):
    led(PD, (-2.8 + i * 0.5, 3.4, zt), ('led_green', 'led_cyan', 'led_pink', 'led_violet', 'led_red')[i], 'Rail LED')
header(PD, (3.0, 0.0, zt), 4, 2, label='Telemetry header', rot=90)

# ================= FLIGHT CONTROLLER =================
FC = asm('FLIGHT_CONTROLLER', 'Flight Controller', 'electronic', 'Triple-redundant IMU flight controller running a 1 kHz attitude loop on a 480 MHz Cortex-M7.',
         {'MCU': 'STM32H743 Cortex-M7 480 MHz', 'IMUs': '3x (ICM-42688-P, BMI088, ICM-20948)', 'Baro': 'MS5611 ×2', 'Loop rate': '8 kHz gyro / 1 kHz control',
          'I/O': '14 PWM, 8 UART, 4 CAN, 2 I²C', 'Mass': '38 g'}, None,
         extra={'sw': 'ArduPilot / PX4-compatible, NuttX RTOS, custom AetherOS 3.2 control stack'})
FC.parent = ROOT
fz = 3.3
board(FC, 'FC_PCB', (0, 0, fz), 7.4, 7.4, 0.16, 'FC PCB', '8-layer 1 oz impedance-controlled PCB, ENIG, 7.4 × 7.4 cm.', {'Layers': 8, 'Copper': '1 oz', 'Impedance': '50 Ω SE'}, seed=31, vias=120)
zt = fz + 0.08
qfp(FC, (0, 0.4, zt), 2.4, 20, 'STM32H743 MCU', 'Dual-issue Cortex-M7 480 MHz, 2 MB flash, 1 MB RAM', {'Core': 'Cortex-M7 480 MHz', 'Flash': '2 MB', 'RAM': '1 MB', 'Package': 'LQFP-144'},
    extra={'sw': 'NuttX 12 RTOS; PX4 stack; DMA-driven sensor drivers'})
for k, (x, y) in enumerate([(-2.3, 2.4), (2.4, 2.5), (-2.4, -2.4)]):
    soic(FC, (x, y, zt), 0.55, 0.75, 4, ('IMU ICM-42688-P', 'IMU BMI088', 'IMU ICM-20948')[k], '6-axis MEMS IMU, LGA-14, vibration-isolated', {'Gyro noise': '2.8 mdps/√Hz', 'ODR': '32 kHz'})
soic(FC, (2.4, -2.4, zt), 0.5, 0.6, 3, 'Barometer MS5611', 'High-res MEMS pressure sensor', {'Resolution': '10 cm'})
soic(FC, (0.0, -2.6, zt), 0.55, 0.65, 3, 'Magnetometer RM3100', 'Geomagnetic sensor, 13 nT', {'Noise': '13 nT'})
soic(FC, (-1.0, 2.6, zt), 0.9, 1.1, 4, 'CAN transceiver TCAN1044', 'CAN-FD transceiver', {'Rate': '8 Mbit/s'})
soic(FC, (1.0, 2.6, zt), 0.9, 1.1, 4, 'Flash W25N01', '1 Gbit log flash', {'Capacity': '1 Gb'})
crystal(FC, (-1.8, 0.4, zt), 'XTAL 25 MHz'); crystal(FC, (1.8, 0.4, zt), 'XTAL 32.768 kHz')
for i in range(3):
    transistor(FC, (-3.0, -1.0 + i * 0.7, zt), 'PWM driver', 0, sz=0.45, desc='Level-shifter / PWM buffer')
for i in range(30):
    x = -3.0 + (i % 10) * 0.65; y = -3.2 + (i // 10) * 0.28 - 0.0
    passive(FC, (x, y, zt), ('R', 'C', 'L')[i % 3], 0 if i % 2 else 90, ('10k', '100n', 'BLM')[i % 3])
for i in range(8):
    led(FC, (-2.9 + i * 0.5, 3.35, zt), ('led_green', 'led_cyan', 'led_pink', 'led_violet')[i % 4], 'Status LED')
connector(FC, (3.65, 0.0, zt), (1.0, 0.9, 0.5), 'USB-C', 'USB 2.0 Type-C, DFU & MAVLink', {'Standard': 'USB-C 2.0'}, rot=0)
connector(FC, (0.0, 3.7, zt), (1.1, 1.0, 0.25), 'microSD slot', 'Push-push microSD, flight logging', {'Interface': 'SDIO 4-bit'}, role='solder', rot=90)
header(FC, (-3.2, 0.0, zt), 8, 1, label='ESC signal header', rot=90)
header(FC, (3.2, -3.2, zt), 6, 1, label='GPS UART header')
for k in range(4):
    connector(FC, (-3.65, 1.2 + k * 0.5, zt), (0.7, 0.45, 0.4), 'JST-GH', 'JST-GH 6-pin sensor port', {'Pitch': '1.25 mm'}, role='white', rot=0, opening=False)
for i in range(6):
    elcap(FC, (-2.5 + i * 0.8, -3.1, zt), 0.2, 0.35, '10uF')

# ================= SBC =================
SB = asm('SBC', 'NOVA-N5 Companion SBC', 'electronic', 'Edge-AI single-board computer: 8-core Arm CPU, 40-TOPS NPU, 16 GB LPDDR5, running Linux and the autonomy stack.',
         {'SoC': 'Nova N5 (8× Arm A78AE @ 2.8 GHz)', 'NPU': '40 TOPS int8', 'RAM': '16 GB LPDDR5-6400', 'Storage': '256 GB eMMC + NVMe', 'Power': '15 W typ. / 25 W peak', 'Mass': '46 g'}, None,
         extra={'sw': 'Ubuntu 24.04 aarch64, ROS 2 Jazzy, PX4 uXRCE-DDS bridge, TensorRT-class runtime'})
SB.parent = ROOT
sz_ = 5.4
board(SB, 'SBC_PCB', (0, 0, sz_), 8.0, 6.4, 0.16, 'SBC PCB', '10-layer HDI board, 8.0 × 6.4 cm.', {'Layers': 10, 'Process': 'HDI 3+N+3'}, seed=41, vias=100)
zt = sz_ + 0.08
bga(SB, (0.0, 0.2, zt), 2.4, 'Nova N5 SoC', '8-core 2.8 GHz Arm SoC with 40 TOPS NPU, 5 nm.', {'CPU': '8× A78AE', 'NPU': '40 TOPS', 'Node': '5 nm', 'TDP': '15 W'}, extra={'sw': 'Linux 6.8 BSP, NPU runtime v3'}, h=0.2)
heatsink(SB, (0.0, 0.2, zt + 0.5), 2.4, 2.4, 1.1, 8, 'SoC heatsink', 'Pin-fin heatsink with vapour-chamber base', {'Rth': '1.8 K/W'})
for k, (x, y) in enumerate([(-2.4, 1.9), (2.4, 1.9), (-2.4, -1.5), (2.4, -1.5)]):
    bga(SB, (x, y, zt), 1.1, 'LPDDR5 memory', '4 GB LPDDR5-6400 package-on-board', {'Capacity': '4 GB', 'Speed': '6400 MT/s'}, h=0.07, lid=False)
bga(SB, (-2.9, -2.4, zt), 1.0, 'eMMC 256GB', 'e.MMC 5.1 storage', {'Capacity': '256 GB'}, h=0.06, lid=False)
bga(SB, (-1.2, -2.5, zt), 0.9, 'PMIC NP-8', 'Multi-rail power management IC', {'Rails': 14}, h=0.05, lid=False)
soic(SB, (2.0, -2.6, zt), 0.9, 1.1, 4, 'USB hub controller', '4-port USB 3.0 hub', {})
soic(SB, (2.9, -0.5, zt), 0.9, 1.1, 4, 'Ethernet PHY', 'Gigabit Ethernet PHY', {})
# wifi module + shield can
p = P('WiFi_Module', SB, 'Wi-Fi 6E / BT module', 'electronic', 'Tri-band Wi-Fi 6E 2×2 + Bluetooth 5.3 module with shield can.', {'Standard': 'Wi-Fi 6E 802.11ax', 'BT': '5.3'}, extra={'sw': 'mac80211 + iwlwifi driver'})
p.box((-1.6, -2.2, zt + 0.18), (1.7, 1.2, 0.35), 'solder'); p.box((-1.6, -2.2, zt + 0.37), (1.4, 0.95, 0.02), 'dark_alu'); p.done()
# M.2 slot
connector(SB, (1.0, -2.55, zt), (2.2, 0.5, 0.35), 'M.2 NVMe slot', 'M.2 Key-M PCIe Gen4 x4', {'Lanes': 'x4'}, role='dark_alu', opening=False)
# ports along edge
connector(SB, (4.15, 2.1, zt), (1.6, 1.4, 1.1), 'USB-A 3.0', 'Stacked USB 3.0 port', {}, role='solder', rot=90)
connector(SB, (4.15, 0.5, zt), (1.6, 1.4, 1.1), 'RJ45 GbE', 'Gigabit Ethernet MagJack', {'Speed': '1 Gbit/s'}, role='solder', rot=90)
connector(SB, (4.15, -1.3, zt), (1.2, 0.9, 0.55), 'micro-HDMI', 'HDMI 2.1 D-type', {'Standard': 'HDMI 2.1'}, role='alu', rot=90)
connector(SB, (4.15, -2.6, zt), (1.0, 0.9, 0.45), 'USB-C PD', 'USB-C power-in + DisplayPort alt-mode', {'Power': '15 V / 3 A'}, role='alu', rot=90)
header(SB, (-3.2, 1.0, zt), 20, 2, label='40-pin GPIO header', rot=90)
for i in range(4):
    connector(SB, (-0.9 + i * 0.9, 3.05, zt), (0.7, 0.4, 0.4), 'MIPI-CSI FFC', '22-pin 0.5 mm FFC for MIPI camera', {'Lanes': 4}, role='white', opening=False)
for i in range(34):
    passive(SB, (-3.6 + (i % 17) * 0.44, -3.0 + (i // 17) * 0.28, zt), ('C', 'R')[i % 2], 0, ('100n', '4k7')[i % 2])
for i in range(3):
    inductor(SB, (-2.1 + i * 1.2, 2.9, zt), 0.9, '1uH')
led(SB, (3.5, 3.0, zt), 'led_cyan', 'Power LED'); led(SB, (3.2, 3.0, zt), 'led_pink', 'Activity LED')

print('stack1 done', len(bpy.data.objects))
