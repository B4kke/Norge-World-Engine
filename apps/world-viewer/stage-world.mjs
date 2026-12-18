// Pin the real tile, including its verification bundles, for same-origin offline play.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import files from './snapshot.lock.json' with { type: 'json' };

const commit = 'ca5287b866c99e7e054377dd2908f69802538ab9';
const digest = data => createHash('sha256').update(data).digest('hex');
await Promise.all(Object.entries(files).map(async ([name, expected]) => {
  const path = 'nannestad-preview-1/' + name;
  const target = resolve(import.meta.dirname, 'public', path);
  const local = await readFile(target).catch(() => null);
  if (local && digest(local) === expected) return;
  let bytes;
  try {
    bytes = execFileSync('git', ['show', commit + ':' + path], {
      cwd: import.meta.dirname, maxBuffer: 8 << 20, stdio: ['ignore','pipe','ignore'],
    });
  } catch {
    const response = await fetch('https://raw.githubusercontent.com/B4kke/Norge-World-Engine/' + commit + '/' + path);
    if (!response.ok) throw new Error(path + ' HTTP ' + response.status);
    bytes = new Uint8Array(await response.arrayBuffer());
  }
  if (digest(bytes) !== expected) throw new Error('Snapshot checksum mismatch ' + path);
  await mkdir(dirname(target), { recursive: true });
  await writeFile(target, bytes);
}));
