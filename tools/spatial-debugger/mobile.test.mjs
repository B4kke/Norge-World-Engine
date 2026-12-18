import test from 'node:test';
import assert from 'node:assert/strict';
import {webcrypto} from 'node:crypto';
import {assertSha256} from './integrity.mjs';
import {sampleAxis} from './terrain-view.mjs';
import {allowedClient,privateLan} from './lan-policy.mjs';

test('HTTP verifies the same SHA-256 as Web Crypto and rejects changed bytes',async()=>{
  const bytes=new TextEncoder().encode('abc').buffer;
  const expected='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad';
  for(const subtle of [null,webcrypto.subtle]){
    assert.equal(await assertSha256(bytes,expected,'test',subtle),bytes);
    await assert.rejects(assertSha256(new ArrayBuffer(3),expected,'test',subtle),/Ugyldig kontrollsum/);
  }
});
test('mobile terrain sample is bounded, ordered, and retains both source edges',()=>{
  assert.deepEqual(sampleAxis(3,257),[0,1,2]);
  const axis=sampleAxis(600,257);
  assert.equal(axis.length,257);
  assert.equal(axis[0],0);assert.equal(axis.at(-1),599);
  assert.ok(axis.every((n,i)=>i===0||n>axis[i-1]));
});
test('LAN is opt-in and only admits private clients on the bound subnet',()=>{
  const lan={address:'10.0.0.14',netmask:'255.255.255.0'};
  assert.equal(privateLan('100.64.1.1'),false);
  assert.equal(privateLan('172.32.1.1'),false);
  assert.equal(privateLan('172.16.1.1'),true);
  assert.equal(allowedClient('127.0.0.1',null),true);
  assert.equal(allowedClient('10.0.0.25',null),false);
  assert.equal(allowedClient('10.0.0.25',lan),true);
  assert.equal(allowedClient('10.0.1.25',lan),false);
  assert.equal(allowedClient('8.8.8.8',lan),false);
});
