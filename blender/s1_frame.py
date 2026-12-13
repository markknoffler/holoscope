exec(open('hl.py').read(), globals())
clear_scene()
ROOT = root('AETHER-X7')
ROOT['label'] = 'AETHER-X7 Survey Quadrotor'
ROOT['kind'] = 'system'
ROOT['desc'] = 'Heavy-lift autonomous survey quadrotor with onboard FPGA vision pipeline, SBC companion computer, lidar, thermal and optical sensor suite.'
ROOT['specs'] = json.dumps({'Wheelbase': '440 mm', 'Max takeoff mass': '4.2 kg', 'Endurance': '38 min', 'Max speed': '24 m/s', 'Service ceiling': '5200 m', 'Designer': 'Helion Dynamics'})

# ================= AIRFRAME =================
AF = asm('ASM_Airframe', 'Airframe', 'mech',
         'Carbon-fibre monocoque chassis: sandwich plates, tapered arms, titanium fasteners and composite landing gear.',
         {'Material': 'T700 carbon fibre, 3K twill', 'Mass': '412 g', 'Arm length': '215 mm', 'Plate thickness': '3 mm', 'Fasteners': 'Ti-6Al-4V M3'})

# bottom plate
p = P('BottomPlate', AF, 'Bottom Plate', 'mech', '3 mm carbon sandwich plate carrying the battery cradle and power distribution.',
      {'Material': 'T700 carbon', 'Thickness': '3 mm', 'Mass': '58 g', 'Finish': 'Matte clear coat'})
oct_pts = [(7.4 * math.cos(math.radians(22.5 + 45 * i)), 7.4 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
p.prism(oct_pts, -0.15, 0.15, 'carbon')
for i in range(8):
    a = math.radians(22.5 + 45 * i)
    p.cyl((5.2 * math.cos(a), 5.2 * math.sin(a), 0.16), 0.9, 0.03, 'dark_alu', seg=18)   # lightening discs
p.torus((0, 0, 0.17), 3.0, 0.04, 'violet', 36, 6)
p.torus((0, 0, 0.17), 1.2, 0.04, 'violet', 36, 6)
p.done()

# top plate
p = P('TopPlate', AF, 'Top Plate', 'mech', 'Top carbon plate with antenna mast cut-outs, vents and lidar mounting ring.',
      {'Material': 'T700 carbon', 'Thickness': '3 mm', 'Mass': '51 g'})
p.prism(oct_pts, 8.55, 8.85, 'carbon')
for i in range(8):
    a = math.radians(22.5 + 45 * i)
    p.box((5.4 * math.cos(a), 5.4 * math.sin(a), 8.87), (1.6, 0.3, 0.03), 'dark_alu', (0, 0, math.degrees(a)))
p.torus((0, 0, 8.88), 2.2, 0.05, 'violet', 36, 6)
p.done()

# arms
ARMS = [(45, 'FR'), (135, 'FL'), (225, 'RL'), (315, 'RR')]
for ang, tag in ARMS:
    a = asm(f'ARM_{tag}', f'Arm {tag}', 'mech', 'Tapered carbon arm with aluminium root clamp, motor mount plate and navigation light.',
            {'Material': 'T700 carbon tube-in-shell', 'Length': '215 mm', 'Mass': '71 g'}, AF)
    p = P(f'ArmShell_{tag}', a, f'Arm Shell {tag}', 'mech', 'Tapered clam-shell arm, carbon with foam core, rib reinforced.', {'Material': 'T700 carbon', 'Core': 'Rohacell 31'})
    poly_arm(p, ang, 4.5, 21.5, 2.6, 1.9, -0.2, 0.9, 'carbon')
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for k in range(7):
        r = 6.5 + k * 2.1
        p.box((ca * r, sa * r, 0.92), (0.14, 2.0 - k * 0.1, 0.03), 'dark_alu', (0, 0, ang))
    p.done()
    p = P(f'ArmClamp_{tag}', a, f'Root Clamp {tag}', 'mech', 'CNC 7075-T6 aluminium clamp; four Ti M3 cap screws, 0.9 N·m.', {'Material': '7075-T6', 'Torque': '0.9 N·m'})
    p.box((ca * 6.3, sa * 6.3, 0.35), (3.0, 3.1, 1.6), 'alu', (0, 0, ang))
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = 6.3 + sx * 1.0, sy * 1.0
            wx, wy = ca * lx - sa * ly, sa * lx + ca * ly
            p.cyl((wx, wy, 1.2), 0.2, 0.2, 'gold', seg=6)
    p.done()
    p = P(f'MotorMount_{tag}', a, f'Motor Mount {tag}', 'mech', 'Motor mounting plate, 16x16 mm M3 pattern, anodised.', {'Material': '6061-T6', 'Pattern': '16x16 mm M3'})
    mx, my = ca * 21.5, sa * 21.5
    p.cyl((mx, my, 0.55), 2.6, 0.4, 'dark_alu', seg=28)
    for k in range(4):
        b = math.radians(45 + 90 * k + ang)
        p.cyl((mx + 1.15 * math.cos(b), my + 1.15 * math.sin(b), 0.8), 0.14, 0.18, 'gold', seg=6)
    p.done()
    # nav light
    p = P(f'NavLight_{tag}', a, f'Nav Light {tag}', 'electronic', 'High-brightness navigation LED strip with lens, 3 W.', {'Colour': 'red/green', 'Power': '3 W'})
    role = 'led_red' if ang in (135, 225) else 'led_green'
    p.box((ca * 17.5, sa * 17.5, 1.05), (1.4, 0.5, 0.28), role, (0, 0, ang))
    p.done()

# standoff columns
for i, (sx, sy) in enumerate([(3.55, 3.55), (-3.55, 3.55), (-3.55, -3.55), (3.55, -3.55)]):
    p = P(f'StandoffColumn_{i+1}', AF, f'Standoff Column {i+1}', 'mech', 'Stack standoffs, 6061 aluminium hex, M3.', {'Material': '6061-T6', 'Height': '85 mm', 'Thread': 'M3'})
    for k in range(4):
        z0 = 0.15 + k * 2.1
        p.cyl((sx, sy, z0 + 0.95), 0.3, 1.9, 'alu', seg=6)
        p.cyl((sx, sy, z0 + 1.95), 0.18, 0.2, 'dark_alu', seg=8)
    p.cyl((sx, sy, 8.95), 0.28, 0.2, 'gold', seg=6)
    p.done()

# landing gear
for i, ang in enumerate((45, 135, 225, 315)):
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    p = P(f'LandingLeg_{i+1}', AF, f'Landing Leg {i+1}', 'mech', 'Composite landing leg with elastomer foot, hinge-locked to the arm.', {'Material': 'GFRP', 'Foot': 'Shore 60A rubber'})
    r0, r1 = 13.0, 17.5
    pts = []
    N = 8
    for k in range(N):
        t = k / (N - 1)
        r = r0 + (r1 - r0) * t; z = -0.2 - 8.2 * (t ** 0.8)
        p.box((ca * r, sa * r, z), (0.9, 0.9, 1.45), 'carbon', (0, 0, ang))
    p.box((ca * r1, sa * r1, -8.65), (2.2, 2.2, 0.5), 'rubber', (0, 0, ang))
    p.done()
print('frame done', len([o for o in bpy.data.objects]))
