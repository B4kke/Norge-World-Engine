import {sha256} from '@noble/hashes/sha2.js';
const hex = bytes => Array.from(bytes, n => n.toString(16).padStart(2, '0')).join('');
export async function assertSha256(bytes, expected, name, subtle = globalThis.crypto?.subtle) {
  const value = hex(subtle ? new Uint8Array(await subtle.digest('SHA-256', bytes)) : sha256(new Uint8Array(bytes)));
  if (value !== expected) throw Error('Ugyldig kontrollsum: ' + name);
  return bytes;
}
