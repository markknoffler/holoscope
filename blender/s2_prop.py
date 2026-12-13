exec(open('hl.py').read(), globals())
ROOT = bpy.data.objects['AETHER-X7']
PR = asm('ASM_Propulsion', 'Propulsion System', 'electronic',
         'Four independent brushless propulsion pods: outrunner motor, 4-in-1-class ESC, and 10.5-inch carbon prop. Each pod is driven by a 48 kHz field-oriented controller.',
         {'Thrust (each)': '2.4 kgf @ 6S', 'Config': 'X-quad, CW/CCW pairs', 'Total static thrust': '9.6 kgf', 'Efficiency': '8.1 g/W hover', 'Prop': '10.5x4.5 carbon'})
random.seed(4)
for ang, tag in [(45, 'FR'), (135, 'FL'), (225, 'RL'), (315, 'RR')]:
    cw = tag in ('FR', 'RL')
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    mx, my = ca * 21.5, sa * 21.5
    M = asm(f'MOTOR_{tag}', f'Motor Pod {tag}', 'electronic', f'Outrunner BLDC motor pod {tag}, {"clockwise" if cw else "counter-clockwise"} rotation.',
            {'Model': 'HX-4114 KV380', 'Kv': '380 rpm/V', 'Max power': '980 W', 'Max current': '42 A', 'Mass': '148 g', 'Rotation': 'CW' if cw else 'CCW'}, PR)
    z0 = 0.8
    # stator
    p = P(f'Stator_{tag}', M, f'Stator {tag}', 'electronic', '12-slot stator, 0.2 mm M19 silicon-steel laminations with 3-phase copper winding (Y connection).',
          {'Slots': 12, 'Lamination': '0.2 mm M19', 'Winding': '3-phase Y, 0.45 mm Cu', 'Turns': '16T', 'Resistance': '42 mΩ'}, extra={'sw': 'FOC sensorless observer; back-EMF zero crossing'})
    p.cyl((mx, my, z0 + 1.0), 0.95, 1.4, 'dark_alu', seg=28)
    for k in range(12):
        b = math.radians(30 * k)
        tx, ty = mx + 1.5 * math.cos(b), my + 1.5 * math.sin(b)
        p.box((tx, ty, z0 + 1.0), (1.2, 0.36, 1.4), 'dark_alu', (0, 0, 30 * k))
        p.box((mx + 1.98 * math.cos(b), my + 1.98 * math.sin(b), z0 + 1.0), (0.3, 0.7, 1.4), 'dark_alu', (0, 0, 30 * k))
        ph = ('copper', 'gold', 'solder')[k % 3]
        p.box((tx, ty, z0 + 1.0), (1.05, 0.55, 1.6), 'copper' if ph == 'copper' else ('gold' if ph == 'gold' else 'led_pink'), (0, 0, 30 * k))
    p.done()
    # magnets ring + bell
    p = P(f'RotorBell_{tag}', M, f'Rotor Bell {tag}', 'mech', 'CNC-turned aluminium rotor bell with 14 N52H neodymium arc magnets and vented cap.',
          {'Magnets': '14x N52H arc', 'Poles': '14', 'Bell material': '7075-T6', 'Run-out': '< 0.03 mm'})
    p.lathe((mx, my, z0 + 1.0), [(2.15, -0.8), (2.55, -0.8), (2.55, 0.8), (2.25, 1.05), (0.9, 1.1), (0.9, 0.85), (2.15, 0.8)], 'alu', 36)
    for k in range(14):
        b = math.radians(360 / 14 * k)
        p.box((mx + 2.04 * math.cos(b), my + 2.04 * math.sin(b), z0 + 1.0), (0.14, 0.6, 1.4), 'violet' if k % 2 else 'dark_alu', (0, 0, math.degrees(b)))
    for k in range(6):
        b = math.radians(60 * k + 10)
        p.box((mx + 1.55 * math.cos(b), my + 1.55 * math.sin(b), z0 + 1.12), (0.7, 0.25, 0.04), 'carbon', (0, 0, math.degrees(b)))
    p.done()
    # shaft + bearing + prop nut
    p = P(f'Shaft_{tag}', M, f'Shaft & Bearings {tag}', 'mech', 'Hardened 4 mm steel shaft on two 693ZZ ball bearings.', {'Bearings': '2x 693ZZ', 'Shaft': '4 mm 440C', 'Preload': '3 N'})
    p.cyl((mx, my, z0 + 1.3), 0.2, 2.6, 'solder', seg=12)
    p.cyl((mx, my, z0 + 0.35), 0.5, 0.55, 'dark_alu', seg=18)
    p.done()
    # base + cooling slots
    p = P(f'MotorBase_{tag}', M, f'Motor Base {tag}', 'mech', 'Vented base with 8 cooling slots and 4x M3 mount; hall-sensor-ready.', {'Material': '6061-T6', 'Cooling': '8 radial slots'})
    p.lathe((mx, my, z0), [(0.0, -0.2), (1.9, -0.2), (1.9, 0.2), (0.0, 0.2)], 'dark_alu', 28)
    for k in range(8):
        b = math.radians(45 * k + 22.5)
        p.box((mx + 1.35 * math.cos(b), my + 1.35 * math.sin(b), z0 + 0.2), (0.7, 0.2, 0.05), 'chip', (0, 0, math.degrees(b)))
    p.done()
    # phase wires
    p = P(f'PhaseWires_{tag}', M, f'Phase Wires {tag}', 'mech', '3x 16 AWG silicone phase leads with bullet connectors.', {'Gauge': '16 AWG', 'Connector': '3.5 mm bullet'})
    for k, rr in enumerate(('copper', 'gold', 'solder')):
        for s in range(8):
            t = s / 7
            r = 3.0 + (13.5 - 3.0) * t
            p.cyl((ca * r, sa * r + (k - 1) * 0.45, 1.15 - 0.2 * math.sin(t * math.pi)), 0.15, 1.6, rr, axis='x' if abs(ca) > abs(sa) else 'y', seg=6, rot=(0, 0, ang) if False else None)
    p.done()
    # prop
    p = P(f'Propeller_{tag}', M, f'Propeller {tag}', 'mech', '10.5-inch twin-blade carbon propeller, variable pitch twist 18°→8°, balanced < 0.05 g·cm.',
          {'Diameter': '10.5 in (267 mm)', 'Pitch': '4.5 in', 'Blades': 2, 'Material': 'Toray T300 carbon', 'Mass': '14 g', 'Rotation': 'CW' if cw else 'CCW', 'Tip speed': '182 m/s @ 12 krpm'})
    pz = z0 + 2.7
    p.cyl((mx, my, pz), 0.95, 0.5, 'alu', seg=24)
    p.cyl((mx, my, pz + 0.38), 0.55, 0.28, 'dark_alu', seg=6)
    spin = 1 if cw else -1
    for bl in range(2):
        base = bl * 180 + ang * 0 + 20
        for sec in range(12):
            t = sec / 11
            r = 1.2 + t * 11.8
            chord = 2.3 * (1 - 0.6 * t ** 1.6) * (0.55 + 0.45 * math.sin(min(1, t * 2.6) * math.pi / 2))
            pitch = 18 - 10 * t
            bx, by = r * math.cos(math.radians(base)), r * math.sin(math.radians(base))
            p.box((mx + bx, my + by, pz + 0.05), (1.15, chord, 0.09), 'carbon', (pitch * spin, 0, base))
    p.done()
    # ESC
    E = asm(f'ESC_{tag}', f'ESC {tag}', 'electronic', 'Compact 3-phase 60 A motor driver with current sensing and gate drivers.',
            {'Rating': '60 A continuous / 80 A burst', 'Input': '3-6S (12–25.2 V)', 'PWM': '48 kHz FOC', 'Telemetry': 'DShot1200 + bidirectional', 'Mass': '11 g'}, M,
            extra={'sw': 'AM32-derived open firmware; DShot1200, bidirectional RPM telemetry'})
    ex, ey, ez = ca * 9.5, sa * 9.5, 1.0
    rot = ang
    board(E, f'ESC_PCB_{tag}', (ex, ey, ez), 3.4, 2.0, 0.12, f'ESC PCB {tag}', '4-layer 2 oz copper PCB, ENIG finish, 3.4 × 2.0 cm.',
          {'Layers': 4, 'Copper': '2 oz', 'Finish': 'ENIG'}, holes=False, rot=(0, 0, rot), traces=True, seed=ang, vias=24)
    zt = ez + 0.06
    def loc(lx, ly):
        return (ex + lx * ca - ly * sa, ey + lx * sa + ly * ca, zt)
    for i in range(6):
        transistor(E, loc(-1.2 + (i % 3) * 0.95, 0.5 if i < 3 else -0.5), 'N-ch MOSFET', rot=rot, desc='Half-bridge power MOSFET, 40 V / 1.6 mΩ, DirectFET', specs={'Vds': '40 V', 'Rds(on)': '1.6 mΩ', 'Id': '100 A'}, sz=0.55)
    soic(E, loc(1.0, 0.45), 0.5, 0.7, 4, 'AM32 MCU STM32G071', 'Cortex-M0+ 64 MHz motor-control MCU', {'Core': 'Cortex-M0+ 64 MHz', 'Flash': '128 KB'}, rot=(0, 0, rot))
    soic(E, loc(1.0, -0.5), 0.5, 0.7, 4, 'Gate driver DRV8300', '3-phase gate driver', {'Peak drive': '1.0/2.0 A'}, rot=(0, 0, rot))
    for j in range(3):
        passive(E, loc(-0.6 + j * 0.45, 0.0), 'C', rot, '22uF')
        passive(E, loc(0.5 + j * 0.3, 0.9), 'R', rot, '2.2R')
        passive(E, loc(0.5 + j * 0.3, -0.9), 'R', rot, '10k')
    elcap(E, loc(-1.55, -0.05), 0.42, 0.9, '1000uF 35V', 'Bulk capacitor')
    elcap(E, loc(-1.55, 0.7), 0.3, 0.7, '470uF 35V')
    p = P(f'ESC_Shunt_{tag}', E, f'Current shunt {tag}', 'electronic', 'Low-ohmic 0.5 mΩ copper-alloy shunt', {'R': '0.5 mΩ'})
    sx, sy, sz = loc(0.0, 0.8)
    p.box((sx, sy, sz + 0.07), (0.7, 0.25, 0.14), 'copper', (0, 0, rot)); p.done()
    for k, rr in enumerate(('copper', 'gold', 'solder')):
        p = P(f'PhasePad_{tag}_{k}', E, f'Phase pad {"ABC"[k]} {tag}', 'electronic', 'Solder pad for motor phase', {})
        px, py, pz2 = loc(1.9, (k - 1) * 0.55)
        p.cyl((px, py, pz2 + 0.03), 0.22, 0.06, rr, seg=14); p.done()
    led(E, loc(1.2, 0.0), 'led_cyan', 'Status LED')
print('prop done', len(bpy.data.objects))
