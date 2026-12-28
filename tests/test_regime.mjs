import { test } from 'node:test';
import assert from 'node:assert/strict';
import { computeRegime, updateRegime, readRegime, stateForSeverity, REGIME_STATES }
  from '../workers/sector-slow/src/regime.js';

function fakeKV() {
  const store = new Map();
  return {
    async get(k) { return store.get(k) ?? null; },
    async put(k, v) { store.set(k, v); },
    async delete(k) { store.delete(k); },
    _store: store,
  };
}

test('stateForSeverity maps the 4 vocabularies', () => {
  assert.equal(stateForSeverity('critical'), 'high');
  assert.equal(stateForSeverity('alert'),    'high');
  assert.equal(stateForSeverity('warn'),     'elevated');
  assert.equal(stateForSeverity('info'),     'normal');
  assert.equal(stateForSeverity(null),       'normal');
  assert.equal(stateForSeverity(undefined),  'normal');
});

test('computeRegime: alert -> high confidence 0.85', () => {
  const r = computeRegime({ severity: 'alert' }, []);
  assert.equal(r.state, 'high');
  assert.equal(r.confidence, 0.85);
});

test('computeRegime: info + rising trend -> transitioning', () => {
  const hist = [1,1,1,1,1,1,1,1,1,1.4].map((v,i)=>({t:i, v}));
  const r = computeRegime({ severity: 'info' }, hist);
  assert.equal(r.state, 'transitioning');
});

test('computeRegime: info + falling trend -> low', () => {
  const hist = [2,2,2,2,2,2,2,2,2,0.5].map((v,i)=>({t:i, v}));
  const r = computeRegime({ severity: 'info' }, hist);
  assert.equal(r.state, 'low');
});

test('updateRegime writes on transition, skips on steady', async () => {
  const kv = fakeKV();
  const env = { SECTOR_KV: kv };
  const a = await updateRegime('x', { severity: 'alert' }, [], env, 1000);
  assert.equal(a.written, true);
  assert.equal(a.record.state, 'high');
  const b = await updateRegime('x', { severity: 'alert' }, [], env, 2000);
  assert.equal(b.written, false);
  const c = await updateRegime('x', { severity: 'info' }, [], env, 3000);
  assert.equal(c.written, true);
  assert.equal(c.transitioned, true);
  assert.equal(c.record.previous_state, 'high');
});

test('readRegime round-trips and returns null when absent', async () => {
  const kv = fakeKV();
  const env = { SECTOR_KV: kv };
  assert.equal(await readRegime('nope', env), null);
  await updateRegime('x', { severity: 'warn' }, [], env, 1000);
  const r = await readRegime('x', env);
  assert.equal(r.state, 'elevated');
  assert.equal(r.schema, 'volatiai.regime.v1');
});

test('REGIME_STATES is exactly 5', () => {
  assert.equal(REGIME_STATES.length, 5);
});
