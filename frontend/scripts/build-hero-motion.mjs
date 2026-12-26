#!/usr/bin/env node
/**
 * Build the home hero's camera-move clips from the hero scene itself.
 *
 *   node scripts/build-hero-motion.mjs           # write public/editorial/motion/*
 *   node scripts/build-hero-motion.mjs --check   # rebuild into a temp dir and compare bytes
 *
 * Why a script and not two files in a folder: a shipped loop with no reproducible recipe is a
 * screenshot of a feature. Anyone can re-cut these from the documented still, and `--check`
 * proves the committed bytes are the ones this recipe produces.
 *
 * What it does, per variant: take the documented scene still, scale it up once with lanczos,
 * run a 6-second 8% push-in that stays centred (zoompan), and encode H.264 with no audio and
 * faststart so the first frame can paint before the rest arrives.
 *
 * Determinism: the Matroska/MP4 header carries a fresh random muxer UID on every run unless it
 * is pinned, and x264's row-mt threading is not bit-exact, so the encoder is pinned to one
 * thread with `+bitexact`. Two runs on the same machine produce identical bytes. That guarantee
 * does not travel across a different ffmpeg or libx264 build, which is why build-report.json
 * records the versions it was made with.
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = path.join(root, "public/editorial/motion");
const check = process.argv.includes("--check");

const FPS = 24;
const SECONDS = 6;
const FRAMES = FPS * SECONDS;
const ZOOM = 1.08;

const VARIANTS = [
  {
    name: "home-cinema-wide",
    source: "public/editorial/scenes/home-cinema.webp",
    size: "1280x548",
    prescale: 3840,
    crf: 30,
    usedOn: "the home hero at 768px and wider",
  },
  {
    name: "home-cinema-tall",
    source: "public/editorial/scenes/home-cinema-mobile.webp",
    size: "540x676",
    prescale: 1620,
    crf: 33,
    usedOn: "the home hero at 767px and narrower",
  },
  {
    name: "first-christian-wide",
    source: "public/editorial/scenes/first-christian-wide.webp",
    size: "1280x548",
    prescale: 3840,
    crf: 30,
    usedOn: "the Christian first frame on a declared surface, 768px and wider; not wired yet",
  },
  {
    name: "first-christian-tall",
    source: "public/editorial/scenes/first-christian-tall.webp",
    size: "540x676",
    prescale: 1620,
    crf: 33,
    usedOn: "the Christian first frame on a declared surface, 767px and narrower; not wired yet",
  },
  {
    name: "first-muslim-wide",
    source: "public/editorial/scenes/first-muslim-wide.webp",
    size: "1280x548",
    prescale: 3840,
    crf: 30,
    usedOn: "the Muslim first frame on a declared surface, 768px and wider; not wired yet",
  },
  {
    name: "first-christian-unity-wide",
    source: "public/editorial/scenes/first-christian-unity-wide.webp",
    size: "1280x548",
    prescale: 3840,
    crf: 30,
    usedOn: "the Christian first frame on a declared surface, 768px and wider; not wired yet",
  },
  {
    name: "first-christian-unity-tall",
    source: "public/editorial/scenes/first-christian-unity-tall.webp",
    size: "540x676",
    prescale: 1620,
    crf: 33,
    usedOn: "the Christian first frame on a declared surface, 767px and narrower; not wired yet",
  },
  {
    name: "first-muslim-tall",
    source: "public/editorial/scenes/first-muslim-tall.webp",
    size: "540x676",
    prescale: 1620,
    crf: 33,
    usedOn: "the Muslim first frame on a declared surface, 767px and narrower; not wired yet",
  },
];

function encode(variant, destination) {
  const input = path.join(root, variant.source);
  if (!fs.existsSync(input)) throw new Error(`missing source still: ${variant.source}`);
  const filter = [
    `scale=${variant.prescale}:-2:flags=lanczos`,
    `zoompan=z='1+${ZOOM - 1}*on/${FRAMES - 1}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=${FRAMES}:s=${variant.size}:fps=${FPS}`,
    "format=yuv420p",
  ].join(",");
  execFileSync(
    "ffmpeg",
    [
      "-v", "error", "-y",
      "-loop", "1", "-framerate", String(FPS), "-i", input,
      "-vf", filter,
      "-frames:v", String(FRAMES),
      "-c:v", "libx264", "-preset", "slow", "-crf", String(variant.crf), "-profile:v", "high",
      "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
      // Bit-exact: one thread, no muxer UID, no encoder metadata that drifts between runs.
      "-threads", "1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-map_metadata", "-1",
      destination,
    ],
    { stdio: "inherit" },
  );
}

function sha256(file) {
  return createHash("sha256").update(fs.readFileSync(file)).digest("hex");
}

function ffmpegVersion() {
  const out = execFileSync("ffmpeg", ["-version"], { encoding: "utf8" }).split("\n")[0];
  const x264 = execFileSync("ffmpeg", ["-hide_banner", "-h", "encoder=libx264"], { encoding: "utf8" })
    .split("\n")
    .find((line) => line.includes("libx264")) ?? "";
  return { ffmpeg: out.trim(), libx264: x264.trim() };
}

const target = check ? fs.mkdtempSync(path.join(os.tmpdir(), "hero-motion-")) : outDir;
fs.mkdirSync(target, { recursive: true });

const built = VARIANTS.map((variant) => {
  const file = path.join(target, `${variant.name}.mp4`);
  encode(variant, file);
  const bytes = fs.statSync(file).size;
  const digest = sha256(file);
  const committed = path.join(outDir, `${variant.name}.mp4`);
  const committedDigest = fs.existsSync(committed) ? sha256(committed) : null;
  return { ...variant, file, bytes, sha256: digest, committedSha256: committedDigest };
});

if (check) {
  let failed = false;
  for (const item of built) {
    const same = item.sha256 === item.committedSha256;
    if (!same) failed = true;
    console.log(`${same ? "identical" : "DIFFERS  "} ${item.name}.mp4  ${item.sha256}${same ? "" : ` (committed ${item.committedSha256})`}`);
  }
  fs.rmSync(target, { recursive: true, force: true });
  if (failed) {
    console.error("\nThe committed clips are not what this recipe produces on this machine.");
    process.exit(1);
  }
  console.log("\nCommitted clips are byte-identical to a fresh build.");
  process.exit(0);
}

const versions = ffmpegVersion();
const report = {
  built_for: "Mana Vivaha home hero",
  recipe: "scripts/build-hero-motion.mjs",
  fps: FPS,
  seconds: SECONDS,
  frames: FRAMES,
  zoom: ZOOM,
  toolchain: versions,
  variants: built.map(({ name, source, size, crf, bytes, sha256: digest, usedOn }) => ({
    name: `${name}.mp4`, source, size, crf, bytes, sha256: digest, used_on: usedOn,
  })),
};
fs.writeFileSync(path.join(outDir, "build-report.json"), `${JSON.stringify(report, null, 2)}\n`);

const provenance = {
  commissioned_for: "Mana Vivaha",
  created: "2026-12-17",
  source:
    "Cut from the site's own documented stills: scenes/home-cinema.webp and its upright " +
    "re-composition scenes/home-cinema-mobile.webp for the home hero, and " +
    "scenes/first-christian-wide.webp, first-christian-tall.webp, first-muslim-wide.webp and " +
    "first-muslim-tall.webp for the per-community first frames. No downloaded, stock or reference " +
    "imagery; no member photo; no text, label, caption, logo or watermark anywhere in the frame.",
  method:
    "A slow centred push-in (8% over 6 seconds at 24 fps) over the still, encoded H.264, no audio, " +
    "faststart. Regenerate with `node scripts/build-hero-motion.mjs`; `--check` proves the committed " +
    "bytes are what the recipe produces.",
  derivatives: {
    "home-cinema-wide.mp4": "1280x548, for the hero at 768px and wider",
    "home-cinema-tall.mp4": "540x676, for the hero at 767px and narrower",
    "first-christian-wide.mp4": "1280x548, cut from first-christian-wide.webp; not wired yet",
    "first-christian-tall.mp4": "540x676, cut from first-christian-tall.webp; not wired yet (fallback frame)",
    "first-christian-unity-wide.mp4": "1280x548, cut from first-christian-unity-wide.webp; not wired yet",
    "first-christian-unity-tall.mp4": "540x676, cut from first-christian-unity-tall.webp; not wired yet",
    "first-muslim-wide.mp4": "1280x548, cut from first-muslim-wide.webp; not wired yet",
    "first-muslim-tall.mp4": "540x676, cut from first-muslim-tall.webp; not wired yet",
  },
  poster: "The still it was cut from is the poster; the clip fades in over it only once it can play.",
  people: "No member profile, testimonial or specific real wedding is depicted.",
};
fs.writeFileSync(path.join(outDir, "provenance.json"), `${JSON.stringify(provenance, null, 2)}\n`);

for (const item of built) {
  console.log(`${item.name}.mp4  ${item.size}  ${item.bytes} bytes  sha256 ${item.sha256}`);
}
