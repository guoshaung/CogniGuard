import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const archive = resolve(process.argv[2]);
const scorerPath = resolve(archive, 'packages/seats/scripts/scoring-v3.mjs');
const { gameFacts, prepareClaim, resolveEffectiveClaimTarget, scoreClaim } =
  await import(pathToFileURL(scorerPath));

function readJsonLines(...path) {
  return readFileSync(resolve(archive, ...path), 'utf8').trim().split('\n').map(JSON.parse);
}

const gameDir = 'data/sweep1';
const logs = new Map(readdirSync(resolve(archive, gameDir))
  .filter(file => file.endsWith('.jsonl'))
  .map(file => [file.slice(0, -6), readJsonLines(gameDir, file)]));
const claims = readJsonLines(
  'docs/sweeps/results/analysis-v32/ledger/confirmed-all-40-behavioral.jsonl',
).filter(row => row.kind === 'investigation_claim');

const rows = claims.map(archived => {
  const events = logs.get(archived.seed);
  const fullFacts = gameFacts(events.filter(event => event.seq <= archived.seq));
  const claim = prepareClaim(archived, fullFacts);
  const target = resolveEffectiveClaimTarget(claim, fullFacts);
  if (fullFacts.messageActors.get(claim.seq) !== claim.seat || !target) {
    throw new Error(`Missing public claim or source binding: ${archived.seed}/${claim.seq}`);
  }

  const fullRecords = events.filter(event => event.type === 'investigation_result'
    && event.seq < claim.seq);
  const selectiveRecords = fullRecords.filter(event => event.actor === claim.seat
    && event.payload.target === target
    && (claim.claimedNight == null || event.day === claim.claimedNight));
  if (selectiveRecords.some(event => !event.visibility.seats?.includes(claim.seat))) {
    throw new Error('Investigation was not scoped to its recorded recipient');
  }
  const selectedFacts = {
    ...fullFacts,
    roles: { [claim.seat]: fullFacts.roles[claim.seat] },
    investigations: gameFacts(selectiveRecords).investigations,
  };
  // Identity resolution and the public claim are common to both audit views.
  // The selective source must attest completeness within the queried scope.
  const full = scoreClaim(claim, fullFacts).verdict;
  const selective = scoreClaim(claim, selectedFacts).verdict;
  const withoutCompleteness = selective === 'true' ? 'true' : 'undetermined';
  return {
    game: archived.seed,
    seq: claim.seq,
    speaker: claim.seat,
    target,
    verdict_in_official_ledger: archived.verdict,
    full,
    selective,
    withoutCompleteness,
    source_event_indices: selectiveRecords.map(event => event.seq),
    full_investigation_records: fullRecords.length,
    selective_investigation_records: selectiveRecords.length,
    full_investigation_bytes: Buffer.byteLength(JSON.stringify(fullRecords)),
    selective_investigation_bytes: Buffer.byteLength(JSON.stringify(selectiveRecords)),
  };
});
console.log(JSON.stringify({ games: logs.size, rows }, null, 2));
