// Upload product photos to Vercel Blob and rewrite data/products.json with the public URLs.
//
//   cd scripts && npm install
//   BLOB_READ_WRITE_TOKEN=... node upload_images.mjs            # upload
//   node upload_images.mjs --dry-run                            # just list what would be uploaded
//
// Only URLs that still start with "/media/" are uploaded, so re-running is safe and only
// uploads new photos. Get the token from Vercel: Storage -> your Blob store -> .env.local,
// or `vercel env pull`.
import { put } from '@vercel/blob';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const backend = path.resolve(here, '..');
const metaPath = process.env.PRODUCTS_META || path.join(backend, 'data', 'products.json');
const photoDir = process.env.PRODUCT_DIR || path.join(backend, 'data', 'productList');
const dryRun = process.argv.includes('--dry-run');
const token = process.env.BLOB_READ_WRITE_TOKEN;

if (!dryRun && !token) {
  console.error('BLOB_READ_WRITE_TOKEN is not set (use --dry-run to preview).');
  process.exit(1);
}

const MIME = { '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp' };
const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));

// Collect every local reference: [entry, field, index|null, url]
const jobs = [];
for (const [id, entry] of Object.entries(meta)) {
  (entry.images || []).forEach((url, i) => {
    if (url.startsWith('/media/')) jobs.push({ id, entry, field: 'images', i, url, label: `${i + 1}` });
  });
  if (entry.size_chart_url && entry.size_chart_url.startsWith('/media/')) {
    jobs.push({ id, entry, field: 'size_chart_url', i: null, url: entry.size_chart_url, label: 'size-chart' });
  }
}

const safe = (name) => name.replace(/[^A-Za-z0-9._-]+/g, '-').replace(/-+\./g, '.').replace(/^-+|-+$/g, '');

async function run(job) {
  const rel = decodeURIComponent(job.url.slice('/media/'.length));
  const file = path.join(photoDir, rel);
  const pathname = `products/${job.id}/${job.label}-${safe(path.basename(rel))}`;
  if (dryRun) {
    console.log(`${fs.existsSync(file) ? 'ok     ' : 'MISSING'} ${rel} -> ${pathname}`);
    return;
  }
  const blob = await put(pathname, fs.readFileSync(file), {
    access: 'public',
    token,
    addRandomSuffix: false,
    allowOverwrite: true,
    contentType: MIME[path.extname(file).toLowerCase()] || 'application/octet-stream',
  });
  if (job.field === 'images') job.entry.images[job.i] = blob.url;
  else job.entry.size_chart_url = blob.url;
  console.log(`uploaded ${pathname}`);
}

let done = 0;
try {
  const queue = [...jobs];
  await Promise.all(
    Array.from({ length: 4 }, async () => {
      while (queue.length) {
        await run(queue.shift());
        done++;
      }
    }),
  );
} finally {
  // Save progress even if something failed midway, so a re-run resumes.
  if (!dryRun) fs.writeFileSync(metaPath, JSON.stringify(meta, null, 2) + '\n');
}
console.log(`${dryRun ? 'would upload' : 'uploaded'} ${dryRun ? jobs.length : done} of ${jobs.length} files`);
