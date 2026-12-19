# Measurement and evidence

Six rules about the evidence itself, each from a case on 2026-12-17/18 where the evidence was produced correctly and read wrongly.

## 1. A screenshot is evidence of a moment, not of a state

At 17:30 a 390 capture was read as a washed-out primary call to action, and the question asked was whether it had been caught mid-animation or was actually disabled. The settled measurement answered it: solid `rgb(238, 211, 163)` on `rgb(52, 27, 38)`, `opacity: 1`, `filter: none`, no `disabled` attribute, no `aria-disabled`, bounds 16 by 174 by 229.7 by 44 at 390 and 60 by 435 by 255.7 by 52 at 1280. The pale render was the entrance animation in flight.

An animation in flight is indistinguishable from a disabled control in a still image. The only way to tell them apart is a settled measurement of the computed style, not a second opinion about the picture.

## 2. A conclusion drawn from a downscaled image is not a finding

At 01:55 a screenshot was read as the live site advertising a festival offer banner, and it was about to be told to the owner. The image was a local build on a fresh store where `backend/paypro.py` seeds three default offers, so the banner was rendering test fixtures. The live API returned `{"offers": []}` and the live HTML contained no "Festival Offers" text at all.

The same image produced a second error in the same minute: three seeded offers at 25%, 20% and 15% read as 30/30/15, because the downscaled image made the first two look alike. Third time in one night for this class. Downscale before sending, and never conclude from the thumbnail.

## 3. A scan must report what it covered

A report of 401 and 403 refusals across the backend opened with its method: all 142 backend test scripts, run twice, once plainly for the real baseline and once through a wrapper that recorded every gate refusal with its case. That sentence is what let the reader judge the findings, because a list of refusals means one thing across 142 scripts and another across the four somebody happened to open.

A narrowed scan cannot support a negative. "No other file does this" is a claim about the scan, not about the repository, unless the scan covered the repository.

## 4. A unique query string does not defeat a shared cache

A cache-busting parameter is a request to the origin. It does not stop a shared cache in front of the origin from answering, and it does not stop a framework cache inside it. Measured on this site: `X-Nextjs-Cache: HIT` on both the plain request and the cache-busted one.

What settled it was not the header but the content: both responses fetched, byte counts compared, SHA-256 compared, and then the HIT body searched for text that only exists in this release, the alt text naming the jasmine braid, the Christian bouquet and the hennaed hands. If the release-only string is in the body, the body is from this release, whatever the header says.

## 5. A test may not be repaired into agreement with the harness

On 2026-12-18 a patch was offered that would have turned 200 failing journey cases green by copying a seeder call the sibling suite already used. The cases would then have asserted the seeder rather than the product. It was refused, left red, and named as an owner decision.

The companion rule is on the spec side: a spec green on the broken build is worse than no spec, which is why the language-switch spec was proven red on the unfixed build before it was accepted. A new test that has never been seen to fail is a test that has not been seen to test anything.

## 6. A backup that has never been opened is not a backup

A `.sha256` sidecar proves the ciphertext downloaded intact. It says nothing about whether the archive can be decrypted, and nothing about whether the data inside is usable. The claim became a claim about recovery only when two bytes of two archives were actually decrypted, and the same drill found that the key lives only on the box being backed up, so the archive is unopenable after exactly the loss it exists for.

The rule for every retention claim: say which one you checked, arrival or recovery, and never let the first stand in for the second.
