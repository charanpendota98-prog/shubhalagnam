# P13 selfie liveness: design (not built)

Problem: /api/verify/selfie accepts any uploaded file, so a selfie can be a photo of a photo or a gallery image.
A server cannot prove liveness from one still. Weak passive checks (glare, frame, moire) already exist and are not proof.

Design:
1. Frontend: capture only via getUserMedia (front camera), no file picker on the selfie step. Android `capture="user"` input is a fallback and is weaker.
2. Server issues a short-lived random nonce + random challenge (turn left / smile / blink), bound to the session and the member id, expiring in 2 minutes, single use.
3. Client records 2-3 frames across the challenge; server verifies the nonce, frame timing, that the face landmark moves as asked (yaw/mouth), and that frames differ.
4. Any low confidence goes to staff review, never an auto-reject. Staff can approve. No biometric template stored; delete frames after review.
5. Flag-gated: SELFIE_LIVENESS off / shadow / enforce.
Needs before build: Cherry's consent wording and retention period (same scoping as P12), Telugu challenge copy, mobile browser support check (iOS Safari / Android Chrome), a11y fallback (staff manual verify) for members who cannot do the challenge.
Not testable here: real camera capture needs a device or browser run on a preview.
