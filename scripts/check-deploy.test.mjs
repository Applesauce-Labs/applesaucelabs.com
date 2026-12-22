import test from 'node:test';
import assert from 'node:assert/strict';
import { check } from './check-deploy.mjs';

const sha = 'a'.repeat(40);
const target = 'https://applesaucelabs.com/version.txt';
const reply = (body, status = 200) => async () => new Response(body, { status });

test('only the full release commit on the custom domain proves deployment', async () => {
  let url, options;
  const result = await check(sha, async (...args) => {
    [url, options] = args;
    return new Response(sha + '\n');
  });
  assert.equal(url, target);
  assert.equal(options.redirect, 'manual');
  assert.deepEqual(result, [0, { state: 'deployed', release_sha: sha, target,
    evidence: { observed: sha, status: 200 } }]);
});

test('old, missing or temporarily unavailable marker waits', async () => {
  for (const request of [reply('b'.repeat(40)), reply('', 404), reply('', 503),
    async () => { throw new Error('timeout'); }]) {
    const [code, result] = await check(sha, request);
    assert.equal(code, 75);
    assert.equal(result.state, 'pending');
    assert.ok(result.reason && result.action);
  }
});

test('reject invalid SHA, redirect, truncated or extra evidence', async () => {
  await assert.rejects(check('', reply('')), /full/);
  await assert.rejects(check(sha, reply(sha, 302)), /302/);
  for (const body of [sha.slice(0, 8), sha + 'extra', '<html>']) {
    await assert.rejects(check(sha, reply(body)), /Malformed/);
  }
});
