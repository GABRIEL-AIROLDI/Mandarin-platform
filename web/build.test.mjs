import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtemp, readFile, readdir, rm, writeFile, symlink, cp } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { createHash, randomUUID } from 'node:crypto';

const webRoot = path.dirname(fileURLToPath(import.meta.url));
const nodeModules = path.join(webRoot, 'node_modules');
const publicAssets = [
  'strokes/ARPHICPL.TXT',
  'strokes/一.json',
  'strokes/你.json',
  'strokes/好.json',
  'strokes/我.json',
];

async function makeFixture() {
  const fixture = await mkdtemp(path.join(os.tmpdir(), 'mandarin-build-test-'));
  await cp(webRoot, fixture, {
    recursive: true,
    filter: (source) => {
      const relative = path.relative(webRoot, source);
      return relative === '' || (!relative.split(path.sep).some((part) => ['node_modules', 'dist'].includes(part)) && !relative.startsWith('.build-'));
    },
  });
  await symlink(nodeModules, path.join(fixture, 'node_modules'), 'junction');
  return fixture;
}

function runBuild(cwd) {
  return spawnSync(process.execPath, ['build.mjs'], {
    cwd,
    encoding: 'utf8',
    windowsHide: true,
  });
}

test('build publica somente os cinco recursos permitidos e arquiva o dist anterior', async (t) => {
  const fixture = await makeFixture();
  t.after(() => rm(fixture, { recursive: true, force: true }));
  const lockPath = path.join(os.tmpdir(), `mandarin-web-build-${createHash('sha256').update(fixture).digest('hex').slice(0, 16)}.lock`);
  const oldDist = path.join(fixture, 'dist');
  await import('node:fs/promises').then(({ mkdir }) => mkdir(oldDist, { recursive: true }));
  const oldMarker = `stale-lock-dist-${randomUUID()}`;
  await writeFile(path.join(oldDist, 'index.html'), oldMarker);

  const result = runBuild(fixture);
  assert.equal(result.status, 0, `${result.stdout || ''}${result.stderr || ''}`);
  await assert.rejects(readFile(lockPath), { code: 'ENOENT' }, 'A trava pertencente ao build foi removida ao concluir.');

  const dist = path.join(fixture, 'dist');
  const names = [];
  async function walk(directory, prefix = '') {
    for (const entry of await readdir(directory, { withFileTypes: true })) {
      const relative = prefix ? `${prefix}/${entry.name}` : entry.name;
      if (entry.isDirectory()) await walk(path.join(directory, entry.name), relative);
      else {
        assert.equal(entry.isFile(), true, `Tipo de arquivo inesperado: ${relative}`);
        names.push(relative);
      }
    }
  }
  await walk(dist);
  for (const asset of publicAssets) {
    assert.ok(names.includes(asset), `Recurso ausente: ${asset}`);
    assert.deepEqual(
      await readFile(path.join(dist, ...asset.split('/'))),
      await readFile(path.join(fixture, 'public', ...asset.split('/'))),
    );
  }
  assert.ok(names.includes('index.html'));
  assert.notEqual(await readFile(path.join(dist, 'index.html'), 'utf8'), oldMarker);
  assert.equal(names.length, new Set(names).size);
  const archiveCandidates = (await readdir(os.tmpdir(), { withFileTypes: true }))
    .filter((entry) => entry.isDirectory() && entry.name.startsWith('mandarin-web-build-archive-'))
    .map((entry) => path.join(os.tmpdir(), entry.name, 'dist', 'index.html'));
  let foundArchivedMarker = false;
  for (const candidate of archiveCandidates) {
    try {
      if ((await readFile(candidate, 'utf8')) === oldMarker) foundArchivedMarker = true;
    } catch {
      // Ignore archives from unrelated or earlier test runs.
    }
  }
  assert.equal(foundArchivedMarker, true, 'O dist anterior foi movido para fora da área servida.');
});

test('trava de processo encerrado bloqueia sem removê-la nem alterar o dist publicado', async (t) => {
  const fixture = await makeFixture();
  t.after(() => rm(fixture, { recursive: true, force: true }));
  const exitedChild = spawnSync(process.execPath, ['-e', 'process.exit(0)'], { windowsHide: true });
  assert.equal(exitedChild.status, 0);
  assert.ok(Number.isSafeInteger(exitedChild.pid));
  const lockPath = path.join(os.tmpdir(), `mandarin-web-build-${createHash('sha256').update(fixture).digest('hex').slice(0, 16)}.lock`);
  const staleLock = JSON.stringify({ pid: exitedChild.pid, token: randomUUID() });
  await writeFile(lockPath, staleLock, { flag: 'wx' });
  const dist = path.join(fixture, 'dist');
  await import('node:fs/promises').then(({ mkdir }) => mkdir(dist, { recursive: true }));
  const oldMarker = `stale-lock-dist-${randomUUID()}`;
  await writeFile(path.join(dist, 'index.html'), oldMarker);

  const result = runBuild(fixture);
  assert.notEqual(result.status, 0);
  assert.match(`${result.stdout || ''}${result.stderr || ''}`, /Trava órfã de processo encerrado/);
  assert.equal(await readFile(lockPath, 'utf8'), staleLock);
  assert.equal(await readFile(path.join(dist, 'index.html'), 'utf8'), oldMarker);
});

test('arquivo inesperado interrompe o build e retira a versão anterior da área servida', async (t) => {
  const fixture = await makeFixture();
  t.after(() => rm(fixture, { recursive: true, force: true }));
  const oldDist = path.join(fixture, 'dist');
  await import('node:fs/promises').then(({ mkdir }) => mkdir(oldDist, { recursive: true }));
  const oldMarker = `stale-fixture-${randomUUID()}`;
  await writeFile(path.join(oldDist, 'index.html'), oldMarker);
  const unexpected = path.join(fixture, 'public', 'secrets', 'marcacao.txt');
  await import('node:fs/promises').then(({ mkdir }) => mkdir(path.dirname(unexpected), { recursive: true }));
  await writeFile(unexpected, 'fixture-only-marker');

  const result = runBuild(fixture);
  assert.notEqual(result.status, 0);
  assert.match(`${result.stdout || ''}${result.stderr || ''}`, /Inventário inesperado/);
  await assert.rejects(readFile(path.join(oldDist, 'index.html')), { code: 'ENOENT' });
  assert.equal(await readFile(unexpected, 'utf8'), 'fixture-only-marker');

  const archiveCandidates = (await readdir(os.tmpdir(), { withFileTypes: true }))
    .filter((entry) => entry.isDirectory() && entry.name.startsWith('mandarin-web-build-archive-'))
    .map((entry) => path.join(os.tmpdir(), entry.name, 'dist', 'index.html'));
  let foundArchivedMarker = false;
  for (const candidate of archiveCandidates) {
    try {
      if ((await readFile(candidate, 'utf8')) === oldMarker) foundArchivedMarker = true;
    } catch {
      // Ignore archives from unrelated or earlier test runs.
    }
  }
  assert.equal(foundArchivedMarker, true, 'A versão anterior foi arquivada fora da área servida.');
});

test('build concorrente com PID vivo não remove a trava nem a versão ainda publicada', async (t) => {
  const fixture = await makeFixture();
  t.after(() => rm(fixture, { recursive: true, force: true }));
  const lockPath = path.join(os.tmpdir(), `mandarin-web-build-${createHash('sha256').update(fixture).digest('hex').slice(0, 16)}.lock`);
  const liveLock = JSON.stringify({ pid: process.pid, token: randomUUID() });
  await writeFile(lockPath, liveLock, { flag: 'wx' });
  const dist = path.join(fixture, 'dist');
  await import('node:fs/promises').then(({ mkdir }) => mkdir(dist, { recursive: true }));
  const marker = `active-build-${randomUUID()}`;
  await writeFile(path.join(dist, 'index.html'), marker);

  const result = runBuild(fixture);
  assert.notEqual(result.status, 0);
  assert.match(`${result.stdout || ''}${result.stderr || ''}`, /Já existe um build ativo/);
  assert.equal(await readFile(lockPath, 'utf8'), liveLock);
  assert.equal(await readFile(path.join(dist, 'index.html'), 'utf8'), marker);
});

test('falha de TypeScript também não deixa bundle antigo publicado', async (t) => {
  const fixture = await makeFixture();
  t.after(() => rm(fixture, { recursive: true, force: true }));
  const oldDist = path.join(fixture, 'dist');
  await import('node:fs/promises').then(({ mkdir }) => mkdir(oldDist, { recursive: true }));
  const oldMarker = `stale-ts-fixture-${randomUUID()}`;
  await writeFile(path.join(oldDist, 'index.html'), oldMarker);
  const source = path.join(fixture, 'src', 'main.tsx');
  const sourceText = await readFile(source, 'utf8');
  await writeFile(source, `${sourceText}\nconst syntaxFixture: number = ;\n`);

  const result = runBuild(fixture);
  assert.notEqual(result.status, 0);
  assert.match(`${result.stdout || ''}${result.stderr || ''}`, /TypeScript falhou/);
  await assert.rejects(readFile(path.join(oldDist, 'index.html')), { code: 'ENOENT' });
  const archiveCandidates = (await readdir(os.tmpdir(), { withFileTypes: true }))
    .filter((entry) => entry.isDirectory() && entry.name.startsWith('mandarin-web-build-archive-'))
    .map((entry) => path.join(os.tmpdir(), entry.name, 'dist', 'index.html'));
  let foundArchivedMarker = false;
  for (const candidate of archiveCandidates) {
    try {
      if ((await readFile(candidate, 'utf8')) === oldMarker) foundArchivedMarker = true;
    } catch {
      // Ignore archives from unrelated or earlier test runs.
    }
  }
  assert.equal(foundArchivedMarker, true, 'A versão anterior foi arquivada fora da área servida.');
});
