// Zero-dependency static dev server for Holoscope.
// Binds to all interfaces and prints the Local and Network URLs (open the Network one on a tablet or phone).
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.md': 'text/markdown; charset=utf-8' };
const hidden = /^\/(\.git|node_modules|scripts)(\/|$)/;

const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (hidden.test(p)) { res.writeHead(404).end('Not found'); return; }
  if (p.endsWith('/')) p += 'index.html';
  const file = path.join(root, p);
  if (!file.startsWith(root)) { res.writeHead(403).end(); return; }
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) { res.writeHead(404).end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': types[path.extname(file).toLowerCase()] || 'application/octet-stream', 'Content-Length': st.size, 'Cache-Control': 'no-cache' });
    fs.createReadStream(file).pipe(res);
  });
});

let port = Number(process.env.PORT) || 4200;
server.on('error', (e) => { if (e.code === 'EADDRINUSE') { port++; server.listen(port, '0.0.0.0'); } else throw e; });
server.on('listening', () => {
  const nets = Object.values(os.networkInterfaces()).flat().filter((n) => n && n.family === 'IPv4' && !n.internal);
  console.log('\n  Holoscope dev server\n');
  console.log(`  Local:    http://localhost:${port}/`);
  for (const n of nets) console.log(`  Network:  http://${n.address}:${port}/`);
  console.log('\n  Open a Network URL on your tablet or phone (same Wi-Fi). Ctrl-C to stop.\n');
});
server.listen(port, '0.0.0.0');
