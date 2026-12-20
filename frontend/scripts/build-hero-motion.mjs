#!/usr/bin/env node
/**
 * Build the home hero's film derivatives from the master clip.
 *
 *   node scripts/build-hero-motion.mjs --master /path/to/master.mp4
 *
 * Until 2026-12-20 this script cut a 6-second camera push-in out of the hero *still*, because
 * there was no footage: the "video" on the hero was a zoom over a photograph, and that is the
 * dummy look the owner objected to. The hero now carries real generated motion (see
 * public/editorial/motion/provenance.json for where it came from), so this script's job changed
 * to one it can actually do: turn the downloaded master into the two small files the page
 * requests, and cut the posters from the same frames.
 *
 * The master is not committed - it is 9.7 MB against a 1 GB box - so pass its path. The
 * provenance file records the master's sha256 and the Arena chat it came from.
 *
 * What it does, per variant: take the first 3.4 seconds (the widest framing, before the generated
 * push-in closes on the garland), play it forward then reversed so the last frame meets the
 * first, and encode H.264 with no audio and faststart so the first frame paints before the rest
 * arrives. Frame zero of each clip becomes its poster, so nothing jumps when the clip fades in.
 *
 * Bit-exactness is not claimed across machines (x264 threading and the muxer UID both drift);
 * build-report.json records what this run produced.
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = path.join(root, "public/editorial/motion");
const sceneDir = path.join(root, "public/editorial/scenes");

const masterIndex = process.argv.indexOf("--master");
const master = masterIndex > -1 ? process.argv[masterIndex + 1] : null;
if (!master || !fs.existsSync(master)) {
  console.error("usage: node scripts/build-hero-motion.mjs --master <master mp4>");
  process.exit(2);
}

const FPS = 24;
const SOURCE_SECONDS = 3.4;
const CRF = 33;

const VARIANTS = [
  {
    name: "home-cinema-wide",
    prefilter: "scale=1280:720:flags=lanczos",
    poster: path.join(sceneDir, "home-cinema.webp"),
    posterFilter: "scale=1600:900:flags=lanczos",
    posterSize: "1600x900",
    usedOn: "the home hero at 768px and wider",
  },
  {
    name: "home-cinema-tall",
    prefilter: "crop=864:1080:700:0,scale=720:900:flags=lanczos",
    poster: path.join(sceneDir, "home-cinema-mobile.webp"),
    // The clip is already the 4:5 crop, so its frame zero is the poster as-is.
    posterFilter: "",
    posterSize: "720x900",
    usedOn: "the home hero at 767px and narrower",
  },
];

const sha256 = (file) => createHash("sha256").update(fs.readFileSync(file)).digest("hex");

for (const variant of VARIANTS) {
  const destination = path.join(outDir, `${variant.name}.mp4`);
  // trim -> forward + reversed (drop the duplicated turn frame) -> prefilter -> yuv420p
  const filter = [
    `[0:v]trim=0:${SOURCE_SECONDS},setpts=PTS-STARTPTS,fps=${FPS},split[f][r]`,
    `[r]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[r2]`,
    `[f][r2]concat=n=2:v=1:a=0,${variant.prefilter},format=yuv420p[out]`,
  ].join(";");
  execFileSync(
    "ffmpeg",
    [
      "-v", "error", "-y",
      "-i", master,
      "-filter_complex", filter,
      "-map", "[out]",
      "-c:v", "libx264", "-preset", "slow", "-crf", String(CRF), "-profile:v", "high",
      "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
      "-map_metadata", "-1",
      destination,
    ],
    { stdio: "inherit" },
  );
  // The poster is frame zero of the clip it sits behind.
  execFileSync(
    "ffmpeg",
    [
      "-v", "error", "-y",
      "-i", destination,
      "-frames:v", "1",
      ...(variant.posterFilter ? ["-vf", variant.posterFilter] : []),
      "-q:v", "80",
      variant.poster,
    ],
    { stdio: "inherit" },
  );
  console.log(`${variant.name}: ${fs.statSync(destination).size} bytes -> ${variant.usedOn}`);
}

const report = {
  built_for: "Mana Vivaha home hero",
  recipe: "scripts/build-hero-motion.mjs --master <master mp4>",
  fps: FPS,
  source_seconds_used: SOURCE_SECONDS,
  loop: "forward then reversed, so the clip ends where it starts",
  master_sha256: sha256(master),
  variants: VARIANTS.map((variant) => {
    const file = path.join(outDir, `${variant.name}.mp4`);
    return {
      name: `${variant.name}.mp4`,
      used_on: variant.usedOn,
      bytes: fs.statSync(file).size,
      sha256: sha256(file),
    };
  }),
  posters: VARIANTS.map((variant) => ({
    name: path.basename(variant.poster),
    size: variant.posterSize,
    bytes: fs.statSync(variant.poster).size,
    sha256: sha256(variant.poster),
  })),
};
fs.writeFileSync(path.join(outDir, "build-report.json"), `${JSON.stringify(report, null, 2)}\n`);
console.log("build-report.json written");
