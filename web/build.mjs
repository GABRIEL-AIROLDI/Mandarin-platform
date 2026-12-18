import { createHash, randomUUID } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import {
  lstat,
  mkdir,
  mkdtemp,
  readFile,
  readdir,
  rename,
  rm,
  writeFile,
} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { build as viteBuild } from 'vite';

const webRoot = path.dirname(fileURLToPath(import.meta.url));
const publicRoot = path.join(webRoot, 'public');
const distPath = path.join(webRoot, 'dist');
const allowedPublicFiles = [
  'strokes/ARPHICPL.TXT',
  'strokes/一.json',
  'strokes/你.json',
  'strokes/好.json',
  'strokes/我.json',
];

function fail(message) {
  throw new Error(message);
}

function safeFileName(value) {
  if (typeof value !== 'string' || value.length === 0 || value.startsWith('/') || value.includes('\\')) {
    fail('O build gerou um caminho de arquivo inválido.');
  }
  const segments = value.split('/');
  if (segments.some((segment) => segment === '' || segment === '.' || segment === '..')) {
    fail('O build gerou um caminho de arquivo inválido.');
  }
  return value;
}

async function assertOrdinaryDirectory(filePath, description) {
  let info;
  try {
    info = await lstat(filePath);
  } catch (error) {
    if (error?.code === 'ENOENT') fail(`${description} ausente.`);
    throw error;
  }
  if (!info.isDirectory() || info.isSymbolicLink()) fail(`${description} deve ser um diretório comum.`);
  return info;
}

async function validateAndReadPublicAssets() {
  await assertOrdinaryDirectory(publicRoot, 'web/public');
  const rootEntries = await readdir(publicRoot, { withFileTypes: true });
  if (rootEntries.length !== 1 || rootEntries[0].name !== 'strokes' || !rootEntries[0].isDirectory() || rootEntries[0].isSymbolicLink()) {
    const unexpected = rootEntries.map((entry) => `public/${entry.name}`).join(', ') || '(nenhum)';
    fail(`Inventário inesperado em web/public: ${unexpected}. Permitidos somente os cinco recursos strokes aprovados.`);
  }

  const strokesPath = path.join(publicRoot, 'strokes');
  await assertOrdinaryDirectory(strokesPath, 'web/public/strokes');
  const strokeEntries = await readdir(strokesPath, { withFileTypes: true });
  const actualPaths = strokeEntries.map((entry) => `strokes/${entry.name}`).sort();
  const expectedPaths = [...allowedPublicFiles].sort();
  if (JSON.stringify(actualPaths) !== JSON.stringify(expectedPaths)) {
    const unexpected = actualPaths.filter((item) => !expectedPaths.includes(item));
    const missing = expectedPaths.filter((item) => !actualPaths.includes(item));
    fail(`Inventário inesperado em web/public/strokes (inesperados: ${unexpected.join(', ') || 'nenhum'}; ausentes: ${missing.join(', ') || 'nenhum'}).`);
  }

  const assets = new Map();
  for (const entry of strokeEntries) {
    if (!entry.isFile() || entry.isSymbolicLink()) fail(`Recurso público não é arquivo comum: public/strokes/${entry.name}.`);
    const sourcePath = path.join(strokesPath, entry.name);
    const before = await lstat(sourcePath);
    if (!before.isFile() || before.isSymbolicLink()) fail(`Recurso público não é arquivo comum: public/strokes/${entry.name}.`);
    const contents = await readFile(sourcePath);
    const after = await lstat(sourcePath);
    if (!after.isFile() || after.isSymbolicLink() || before.size !== after.size || before.mtimeMs !== after.mtimeMs) {
      fail(`O recurso público mudou durante a validação: public/strokes/${entry.name}.`);
    }
    assets.set(`strokes/${entry.name}`, {
      contents,
      sha256: createHash('sha256').update(contents).digest('hex'),
    });
  }
  return assets;
}

async function listOutputFiles(directory, prefix = '') {
  const names = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const relative = prefix ? `${prefix}/${entry.name}` : entry.name;
    if (entry.isSymbolicLink()) fail(`O build gerou um link inesperado: ${relative}.`);
    if (entry.isDirectory()) names.push(...(await listOutputFiles(path.join(directory, entry.name), relative)));
    else if (entry.isFile()) names.push(relative);
    else fail(`O build gerou um tipo de arquivo inesperado: ${relative}.`);
  }
  return names.sort();
}

async function archiveCurrentDist() {
  let existing;
  try {
    existing = await lstat(distPath);
  } catch (error) {
    if (error?.code === 'ENOENT') return null;
    throw error;
  }
  // rename moves a symlink itself; it does not follow its target.
  const archive = await mkdtemp(path.join(os.tmpdir(), 'mandarin-web-build-archive-'));
  const archivedDist = path.join(archive, 'dist');
  await rename(distPath, archivedDist);
  return archive;
}

async function acquireBuildLock(lockPath) {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    let handle;
    const owner = { pid: process.pid, token: randomUUID(), identity: null };
    try {
      handle = await (await import('node:fs/promises')).open(lockPath, 'wx', 0o600);
      const openedFile = await handle.stat();
      const pathFile = await lstat(lockPath);
      if (!openedFile.isFile() || !pathFile.isFile() || pathFile.isSymbolicLink() ||
          openedFile.dev !== pathFile.dev || openedFile.ino !== pathFile.ino) {
        fail('O arquivo de trava mudou durante a aquisição.');
      }
      owner.identity = { dev: openedFile.dev, ino: openedFile.ino };
      await handle.writeFile(JSON.stringify({ pid: owner.pid, token: owner.token }));
      await handle.sync();
      const confirmed = await readBuildLockOwner(lockPath);
      if (!confirmed || confirmed.token !== owner.token || confirmed.pid !== owner.pid ||
          confirmed.identity.dev !== owner.identity.dev || confirmed.identity.ino !== owner.identity.ino) {
        fail('O proprietário da trava não foi confirmado após a escrita.');
      }
      return { handle, ...owner };
    } catch (error) {
      await handle?.close();
      if (error?.code !== 'EEXIST') {
        // Never unlink a path unless this invocation acquired and identified it.
        if (owner.identity) await removeOwnedBuildLock(lockPath, owner, { requireToken: false });
        throw error;
      }

      const previous = await readBuildLockOwner(lockPath);
      if (!previous) continue;

      try {
        process.kill(previous.pid, 0);
        fail('Já existe um build ativo para esta cópia do site.');
      } catch (processError) {
        if (processError?.code !== 'ESRCH') throw processError;
        const confirmed = await readBuildLockOwner(lockPath);
        if (!confirmed || confirmed.token !== previous.token || confirmed.pid !== previous.pid ||
            confirmed.identity.dev !== previous.identity.dev || confirmed.identity.ino !== previous.identity.ino) continue;
        fail('Trava órfã de processo encerrado. O build foi bloqueado sem remover a trava; confirme que nenhum build está ativo e remova a trava manualmente antes de tentar novamente.');
      }
    }
  }
  fail('Não foi possível adquirir a trava do build após recuperar uma trava encerrada.');
}

async function readBuildLockOwner(lockPath) {
  let before;
  try {
    before = await lstat(lockPath);
  } catch (error) {
    if (error?.code === 'ENOENT') return null;
    throw error;
  }
  if (!before.isFile() || before.isSymbolicLink()) fail('O arquivo de trava do build não é regular.');
  let data;
  try {
    data = JSON.parse(await readFile(lockPath, 'utf8'));
  } catch {
    fail('A trava existente não tem proprietário verificável; remova-a após confirmar que não há build ativo.');
  }
  const after = await lstat(lockPath).catch((error) => {
    if (error?.code === 'ENOENT') return null;
    throw error;
  });
  if (!after || before.dev !== after.dev || before.ino !== after.ino ||
      !Number.isSafeInteger(data?.pid) || data.pid <= 0 || typeof data?.token !== 'string' || data.token.length < 16) return null;
  return { pid: data.pid, token: data.token, identity: { dev: after.dev, ino: after.ino } };
}

async function removeOwnedBuildLock(lockPath, owner, { requireToken = true } = {}) {
  if (!owner.identity || !owner.token) return;
  let current;
  try {
    const info = await lstat(lockPath);
    if (!info.isFile() || info.isSymbolicLink() || info.dev !== owner.identity.dev || info.ino !== owner.identity.ino) return;
    if (requireToken) current = await readBuildLockOwner(lockPath);
  } catch (error) {
    if (error?.code === 'ENOENT') return;
    throw error;
  }
  if (!requireToken || (current?.token === owner.token && current.pid === owner.pid &&
      current.identity.dev === owner.identity.dev && current.identity.ino === owner.identity.ino)) {
    await rm(lockPath, { force: true });
  }
}

function runTypeScriptCheck() {
  const tscPath = path.join(webRoot, 'node_modules', 'typescript', 'bin', 'tsc');
  const result = spawnSync(process.execPath, [tscPath, '--noEmit'], {
    cwd: webRoot,
    stdio: 'ignore',
    windowsHide: true,
  });
  if (result.error) fail(`TypeScript indisponível: ${result.error.code || 'erro ao iniciar'}.`);
  if (result.status !== 0) fail(`TypeScript falhou (código ${result.status ?? 'indisponível'}).`);
}

async function main() {
  const rootInfo = await assertOrdinaryDirectory(webRoot, 'web');
  const lockPath = path.join(os.tmpdir(), `mandarin-web-build-${createHash('sha256').update(webRoot).digest('hex').slice(0, 16)}.lock`);
  const lock = await acquireBuildLock(lockPath);

  let stagePath;
  let archivePath;
  try {
    stagePath = await mkdtemp(path.join(os.tmpdir(), 'mandarin-web-build-stage-'));
    const stageInfo = await lstat(stagePath);
    if (stageInfo.dev !== rootInfo.dev) fail('A área temporária está em outro volume; não é possível promover o build com segurança.');

    // Move the old site out of the served path before any check can fail.
    archivePath = await archiveCurrentDist();
    const publicAssets = await validateAndReadPublicAssets();
    runTypeScriptCheck();

    const result = await viteBuild({
      configFile: false,
      root: webRoot,
      publicDir: false,
      logLevel: 'error',
      build: {
        outDir: stagePath,
        emptyOutDir: true,
        manifest: false,
        sourcemap: false,
      },
    });

    const results = Array.isArray(result) ? result : [result];
    const generatedFiles = new Set();
    for (const output of results) {
      if (!output || !Array.isArray(output.output)) fail('O Vite não retornou um inventário de build válido.');
      for (const item of output.output) generatedFiles.add(safeFileName(item.fileName));
    }
    for (const assetName of publicAssets.keys()) {
      if (generatedFiles.has(assetName)) fail(`Colisão entre bundle e recurso permitido: ${assetName}.`);
    }

    for (const [relativePath, asset] of publicAssets) {
      const targetPath = path.join(stagePath, ...relativePath.split('/'));
      await mkdir(path.dirname(targetPath), { recursive: true });
      await writeFile(targetPath, asset.contents, { flag: 'wx', mode: 0o644 });
    }

    const expectedFiles = [...generatedFiles, ...publicAssets.keys()].sort();
    const actualFiles = await listOutputFiles(stagePath);
    if (JSON.stringify(actualFiles) !== JSON.stringify(expectedFiles)) {
      fail('O inventário final do bundle não corresponde aos arquivos gerados e recursos aprovados.');
    }
    for (const [relativePath, asset] of publicAssets) {
      const published = await readFile(path.join(stagePath, ...relativePath.split('/')));
      const digest = createHash('sha256').update(published).digest('hex');
      if (digest !== asset.sha256) fail(`O recurso público mudou no staging: ${relativePath}.`);
    }

    try {
      await lstat(distPath);
      fail('web/dist reapareceu durante o build; a promoção foi cancelada.');
    } catch (error) {
      if (error?.code !== 'ENOENT') throw error;
    }
    await rename(stagePath, distPath);
    stagePath = null;
    console.log('Build concluído; o bundle validado foi promovido para web/dist.');
    if (archivePath) console.log('A versão anterior foi preservada fora da área servida.');
  } finally {
    if (stagePath) await rm(stagePath, { recursive: true, force: true });
    await lock.handle.close();
    await removeOwnedBuildLock(lockPath, lock);
  }
}

main().catch((error) => {
  console.error(`Build interrompido: ${error?.message || 'erro inesperado'}`);
  process.exitCode = 1;
});
