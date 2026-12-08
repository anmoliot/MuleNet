import { createHash } from "node:crypto";
import { readFile, readdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontendRoot = fileURLToPath(new URL("..", import.meta.url));

export async function consoleSources(directory = frontendRoot) {
  const files = [
    "src/main.jsx",
    "index.html",
    "package.json",
    "package-lock.json",
    "vite.config.js",
    "Dockerfile",
    "nginx.conf",
    "nginx-main.conf",
    "start-nginx.sh",
    "scripts/build-console-manifest.mjs",
  ];
  for (const entry of await readdir(resolve(directory, "src/platform"), {
    withFileTypes: true,
  })) {
    if (!entry.isFile())
      throw new Error(
        "Unexpected nested console source; extend the manifest explicitly",
      );
    files.push(`src/platform/${entry.name}`);
  }
  return Object.fromEntries(
    await Promise.all(
      files.sort().map(async (path) => [
        path,
        createHash("sha256")
          .update(await readFile(resolve(directory, path)))
          .digest("hex"),
      ]),
    ),
  );
}

if (
  process.argv[1] &&
  fileURLToPath(import.meta.url) === resolve(process.argv[1])
) {
  await writeFile(
    resolve(frontendRoot, "dist/build-manifest.json"),
    JSON.stringify(
      { format: "mulenet-console-v1", source_sha256: await consoleSources() },
      null,
      2,
    ) + "\n",
  );
  console.log("Wrote console source manifest");
}
