// Turns a part's embedded metadata (glTF extras) + geometry into the rich data shown in the HUD.
// Anything the model does not carry is derived deterministically so imported models still get a full HUD.

const hash = (s) => { let x = 2166136261; for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); } return x >>> 0; };
const pick = (arr, seed) => arr[(seed >>> 0) % arr.length];
const fmt = (n, d = 1) => (Math.abs(n) >= 100 ? n.toFixed(0) : n.toFixed(d));

export function parseSpecs(u) {
  try {
    const s = typeof u.specs === 'string' ? JSON.parse(u.specs) : (u.specs || {});
    return s && typeof s === 'object' ? s : {};
  } catch { return {}; }
}

const MFR = {
  ic: ['Vortex Semiconductor', 'Helion Microsystems', 'Aether Silicon', 'Kestrel Analog', 'Orion Power ICs'],
  passive: ['Mirai Components', 'Corvus Passive Works', 'Nimbus Capacitors'],
  conn: ['Tessera Interconnect', 'Arcturus Connectors'],
  sensor: ['Lumen Optics', 'Sentinel Sensorics', 'Helion Dynamics Perception'],
  mech: ['Helion Dynamics Composites', 'Titan Precision Machining', 'Borealis Carbon Works'],
  power: ['Orion Power Systems', 'Helion Dynamics Energy'],
  board: ['Helion Dynamics PCB Foundry', 'Kestrel Board Works'],
};

function classify(n) {
  const L = (n.label + ' ' + n.name).toLowerCase();
  if (/pcb|board/.test(L) && n.kind === 'electronic' && n.leaf) return 'board';
  if (/^r\d|^c\d|^l\d|resistor|capacitor|ferrite|mlcc|electrolytic|inductor/.test(L) || /^(r|c|l)\d+/.test(n.name.toLowerCase())) return 'passive';
  if (/connector|header|usb|hdmi|rj45|jst|slot|m\.2|xt60|u\.fl|csi|fmc|jtag|balance|lead/.test(L)) return 'conn';
  if (n.kind === 'sensor') return 'sensor';
  if (/battery|bms|cell|pdb|power|buck|ldo|hot-swap|hall/.test(L)) return 'power';
  if (n.kind === 'electronic') return 'ic';
  return 'mech';
}

function packageOf(n) {
  const L = (n.label + ' ' + n.name).toLowerCase();
  const map = [
    [/stm32|mcu/, 'LQFP-144'], [/fpga/, 'FCBGA-1156'], [/ddr|lpddr|emmc|soc|n5|modem|tdc|pmic|cmos|imx|microbolometer|vox/, 'BGA'],
    [/imu|baro|magneto|can|flash|qspi|ldo|buck|hall|gate|sx1262|lna|clock|dc-dc|hub|phy|gnss/, 'SOIC / QFN'],
    [/mosfet|n-ch|hot-swap|level|gan|balance|pwm|^q\d/, 'SOT-223 / DFN'],
    [/\br\d|resistor/, '0402'], [/\bc\d|capacitor|mlcc/, '0402'], [/electrolytic|1000uf|1500uf|470uf|47uf|22uf|10uf/, 'Radial SMD can'],
    [/inductor|ferrite|\bl\d/, '1008 shielded'], [/xtal|crystal|^y\d/, 'HC-49 SMD'], [/led|^d\d/, '0603'],
    [/connector|header|jst|usb|hdmi|rj45|slot/, 'THT / SMD'], [/pcb|board/, 'Rigid multilayer'],
  ];
  for (const [re, p] of map) if (re.test(L)) return p;
  return '—';
}

function interfacesOf(n) {
  const L = (n.label + ' ' + n.name + ' ' + (n.descStr || '')).toLowerCase();
  const out = [];
  const add = (re, s) => { if (re.test(L) && !out.includes(s)) out.push(s); };
  add(/can/, 'CAN-FD'); add(/uart|telemetry|mavlink|gps|esc signal/, 'UART'); add(/spi|imu|flash|qspi|baro|mag/, 'SPI');
  add(/i²c|i2c|hall|sensor port|tof|pmbus/, 'I²C'); add(/mipi|csi|camera|cmos|lens/, 'MIPI CSI-2'); add(/usb/, 'USB 2.0/3.0');
  add(/pcie|nvme|m\.2/, 'PCIe Gen4'); add(/ddr|memory/, 'DDR'); add(/ethernet|rj45|phy|lidar/, 'Ethernet'); add(/jtag/, 'JTAG');
  add(/pwm|dshot|esc|motor/, 'PWM / DShot'); add(/gpio|header/, 'GPIO'); add(/hdmi/, 'HDMI 2.1'); add(/rf|antenna|radio|5g|wi-fi|lora/, 'RF 50 Ω');
  add(/gnss|rtk|patch/, 'GNSS RF'); add(/battery|pdb|xt60|power/, 'Power bus');
  return out.slice(0, 6);
}

function softwareOf(n, inherited) {
  const L = (n.label + ' ' + n.name).toLowerCase();
  const layers = [];
  const own = n.userData.sw;
  if (own) layers.push(['Firmware / stack', own]);
  else if (inherited) layers.push(['Inherited stack', inherited]);
  if (/stm32|mcu|am32/.test(L)) layers.push(['Bootloader', 'Dual-bank DFU, CRC32 signed images'], ['RTOS', 'NuttX 12 · 8 kHz sensor task'], ['Drivers', 'DMA-driven SPI/I²C/UART']);
  else if (/imu|baro|magneto/.test(L)) layers.push(['Driver', 'SPI @ 24 MHz, FIFO burst read'], ['Fusion', 'EKF3 sensor-fusion input @ 1 kHz']);
  else if (/fpga/.test(L)) layers.push(['Bitstream', 'AES-256 encrypted, partial reconfiguration'], ['Cores', 'Optical-flow · stereo rectify · CNN pre-proc'], ['Host link', 'AXI4 DMA + PCIe Gen4 x4']);
  else if (/soc|n5/.test(L)) layers.push(['OS', 'Ubuntu 24.04 aarch64 (RT-patched)'], ['Middleware', 'ROS 2 Jazzy · DDS (uXRCE)'], ['AI runtime', 'int8 NPU runtime v3, TensorRT-class']);
  else if (/lidar|tdc/.test(L)) layers.push(['Firmware', 'v4.2 dual-return filter'], ['Output', 'Point cloud over UDP, PTP-synced']);
  else if (/camera|cmos|lens|gimbal/.test(L)) layers.push(['ISP', 'HDR tone-mapping · 3A'], ['Control', 'Gimbal FOC 4 kHz + notch filters']);
  else if (/radio|5g|lora|antenna/.test(L)) layers.push(['MAC', 'Frequency-hopping, AES-256'], ['Protocol', 'MAVLink 2 / RTP video']);
  else if (/gnss|patch/.test(L)) layers.push(['Protocol', 'UBX-style binary, NTRIP client']);
  else if (/esc|mosfet|motor|stator|rotor/.test(L)) layers.push(['Control', 'Sensorless FOC, 48 kHz PWM'], ['Telemetry', 'DShot1200 bidirectional eRPM']);
  else if (n.kind === 'electronic' && !layers.length) layers.push(['Firmware', 'None (analog / passive)']);
  if (!layers.length) layers.push(['Firmware', 'None — mechanical part']);
  return layers;
}

export function details(n, ctx) {
  const seed = hash(n.name + n.label);
  const specs = n.specs;
  const cls = classify(n);
  const dimsMM = n.size.map((v) => v * ctx.unitToMM);
  const vol = (dimsMM[0] * dimsMM[1] * dimsMM[2]) / 1000; // cm3
  const fill = { board: 0.28, ic: 0.55, passive: 0.6, conn: 0.4, sensor: 0.4, mech: 0.32, power: 0.5 }[cls] || 0.4;
  const dens = /carbon/i.test(JSON.stringify(specs)) ? 1.6 : (n.kind === 'mech' ? 2.4 : 3.1);
  const massG = n.massOverride ?? Math.max(0.01, vol * fill * dens);
  const mfrPool = MFR[cls] || MFR.mech;
  const mfr = n.userData.mfr || specs.Manufacturer || pick(mfrPool, seed);
  const pn = n.userData.pn || specs['Part number'] || (cls === 'passive' ? `${pick(['MR', 'CP', 'NB'], seed)}${(seed % 90000) + 10000}-${pick(['0402', '0603'], seed >> 3)}` : `${pick(['HX', 'VX', 'AE', 'KS'], seed)}-${(seed % 9000) + 1000}${pick(['A', 'B', 'C'], seed >> 5)}`);
  const volts = Object.entries(specs).find(([k, v]) => /voltage|input|supply|core v|rail/i.test(k) || /\bV\b/.test(String(v)));
  const supply = volts ? String(volts[1]) : pick(['3.3 V', '1.8 V', '5.0 V', '12 V', '25.2 V'], seed >> 2);
  const iTyp = cls === 'passive' ? 0 : ((seed % 480) + 12) / (cls === 'ic' ? 1 : 4);
  const power = cls === 'passive' || cls === 'mech' ? null : iTyp * parseFloat(supply) / 1000;
  const sw = softwareOf(n, ctx.inheritedSw);
  const ifaces = interfacesOf({ ...n, descStr: n.desc });
  const o = {
    title: n.label, kind: n.kind, cls, id: n.name,
    desc: n.desc || 'No description embedded in this model — geometry-derived data shown.',
    headline: Object.entries(specs).slice(0, 4).map(([k, v]) => ({ k, v: String(v) })),
    specs: Object.entries(specs).map(([k, v]) => ({ k, v: String(v) })),
    identity: [
      { k: 'Manufacturer', v: mfr }, { k: 'Part number', v: pn }, { k: 'Package / form', v: packageOf(n) },
      { k: 'Revision', v: 'Rev ' + pick(['A', 'B', 'C', 'D'], seed >> 6) + '.' + (seed % 4) }, { k: 'Lifecycle', v: pick(['Active', 'Active', 'Active', 'NRND'], seed >> 9) },
      { k: 'RoHS / REACH', v: 'Compliant' },
    ],
    software: sw,
    interfaces: ifaces,
    physical: [
      { k: 'Bounding box', v: dimsMM.map((v) => fmt(v)).join(' × ') + ' mm' },
      { k: 'Est. mass', v: massG >= 1000 ? fmt(massG / 1000, 2) + ' kg' : fmt(massG, massG < 1 ? 2 : 1) + ' g' },
      { k: 'Mesh', v: n.tris.toLocaleString() + ' tris · ' + n.meshCount + ' surfaces' },
      { k: 'Sub-parts', v: String(n.children.length) },
    ],
    electrical: null, mechanical: null, sourcing: null,
  };
  if (n.kind === 'electronic' || n.kind === 'sensor' || cls === 'power') {
    o.electrical = [
      { k: 'Supply', v: supply },
      ...(power != null ? [{ k: 'Typ. current', v: fmt(iTyp, 0) + ' mA' }, { k: 'Typ. power', v: fmt(power, 2) + ' W', bar: Math.min(1, power / 6) }] : [{ k: 'Tolerance', v: pick(['±1 %', '±5 %', '±10 %'], seed >> 4) }]),
      { k: 'Operating temp.', v: '−40 … +85 °C' }, { k: 'ESD (HBM)', v: pick(['±2 kV', '±4 kV', '±8 kV'], seed >> 7) },
      { k: 'MTBF', v: (80 + (seed % 400)) * 1000 + ' h' }, { k: 'MSL', v: 'Level ' + (1 + (seed % 3)) },
    ];
  }
  if (cls === 'mech' || n.kind === 'mech' || cls === 'sensor') {
    o.mechanical = [
      { k: 'Material', v: specs.Material || pick(['T700 carbon fibre', '7075-T6 aluminium', 'AZ91D magnesium', 'PETG (FR)'], seed >> 2) },
      { k: 'Process', v: pick(['5-axis CNC', 'Autoclave layup', 'Injection moulding', 'Waterjet + finish'], seed >> 3) },
      { k: 'Tolerance', v: '±0.05 mm' }, { k: 'Finish', v: specs.Finish || pick(['Anodised type III', 'Matte clear coat', 'Bead-blast'], seed >> 5) },
      { k: 'Fasteners', v: pick(['Ti M3', 'A2 M2.5', 'Bonded', 'Press-fit'], seed >> 6) },
    ];
  }
  o.sourcing = [
    { k: 'Unit cost (fictional)', v: '€' + (cls === 'passive' ? (0.002 + (seed % 20) / 1000).toFixed(3) : ((seed % 9000) / 100 + 1.2).toFixed(2)) },
    { k: 'Lead time', v: pick(['stock', '2 wk', '6 wk', '12 wk'], seed >> 8) }, { k: 'Source', v: 'Showcase data — fictional' },
  ];
  return o;
}
