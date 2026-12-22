import { pathToFileURL } from 'node:url';

const target = 'https://applesaucelabs.com/version.txt';
const fullSha = /^[0-9a-f]{40}$/;
const pending = reason => [75, {
  state: 'pending', reason, action: 'Wait for Pages propagation. Check the Pages build if this persists.',
}];

export async function check(sha, request = fetch) {
  if (!fullSha.test(sha)) throw new Error('Expected a full SUGARHOUSE_RELEASE_SHA');
  let response, body;
  try {
    response = await request(target, {
      redirect: 'manual', cache: 'no-store', signal: AbortSignal.timeout(15000),
    });
    if (response.status === 200) body = await response.text();
  } catch (error) {
    return pending(`Cannot read ${target}: ${error.message}`);
  }
  const status = response.status;
  if ([404, 408, 429].includes(status) || status >= 500) return pending(`HTTP ${status} at ${target}`);
  if (status !== 200) throw new Error(`Unexpected HTTP ${status} at ${target}`);
  const observed = body.replace(/\r?\n$/, '');
  if (!fullSha.test(observed)) throw new Error('Malformed public version marker');
  if (observed !== sha) return pending(`Pages still serves ${observed}`);
  return [0, { state: 'deployed', release_sha: sha, target, evidence: { observed, status } }];
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [code, result] = await check(process.env.SUGARHOUSE_RELEASE_SHA);
  console.log(JSON.stringify(result));
  process.exitCode = code;
}
