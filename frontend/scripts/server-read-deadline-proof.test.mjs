/**
 * The deadline, proven against a backend that accepts the connection and never answers.
 *
 * WHY THIS FILE EXISTS BESIDE server-read-deadline.test.mjs. That file is a static guard:
 * it reads lib/server-read.mjs and the route files and asserts the constant is there and
 * that a store-reading route is rendered on demand. It cannot tell a deadline that aborts
 * from a signal that is inert, because it never opens a socket. This one does: it stands up
 * a real TCP server that completes the handshake and then writes nothing, and measures what
 * a read against it costs. fetch has no default timeout, so without the signal that read is
 * still pending when the platform gives up - the failure #709 fixed.
 *
 * WHAT WAS MEASURED (node 22.24): 810ms on 2026-12-26, and 809ms when the file was re-cut onto
 * main c55a3ade on 2026-12-27, both against the 800ms deadline; the same URL with no signal was
 * still pending at 1500ms in both runs (the control: this is the defect). The bounds are a range
 * - no earlier than 100ms under the deadline, no later than 8s over it - because a busy runner
 * delays the delivery of a timer's rejection, and a tight upper bound would red on load rather
 * than on a regression.
 * The helper's rejection is a TimeoutError, which is the same shape a refused connection
 * throws, so every caller's existing catch keeps its existing answer.
 *
 * THE CONTROL MATTERS AS MUCH AS THE ASSERTION. A test that only checks "rejects quickly"
 * passes against a server that closes the connection, which proves nothing about a hang.
 * The second test pins the hang itself: the same URL without the helper is still waiting,
 * so the first test's result is attributable to the deadline and not to the fixture.
 *
 * The cache dial is the caller's and the deadline is not - both are asserted here at the
 * fetch call, by stubbing global fetch, because that is the layer where "a caller cannot
 * omit it" either holds or does not.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import net from 'node:net';

import {
  serverRead,
  serverReadNoStore,
  SERVER_READ_DEADLINE_MS,
  SERVER_READ_REVALIDATE_S,
} from '../src/lib/server-read.mjs';

/** A server that completes the handshake and never writes a byte, plus its cleanup. */
async function hangingBackend() {
  const sockets = new Set();
  const server = net.createServer((socket) => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
    socket.on('error', () => {});
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  return {
    url: `http://127.0.0.1:${port}/api/vendors/does-not-exist`,
    async close() {
      for (const socket of sockets) socket.destroy();
      await new Promise((resolve) => server.close(resolve));
    },
  };
}

/* Every case carries its own timeout. Without one, the failure mode of a missing deadline is
a hang, not a red: measured on 2026-12-27, the signal was removed from the helper and this file
sat on the open socket until the runner was killed. A case that cannot finish is a case that
reports nothing. */
/* Every case carries its own bound. Without one, the failure mode of a missing deadline is a
   HANG, not a red: measured on 2026-12-27, with the signal removed from the helper this file sat
   on the open socket until the runner was killed. A case that cannot finish reports nothing, so
   the read is raced against a timer that is longer than the deadline and far shorter than the
   platform timeout this test exists to tell it apart from. */
test('a read against a never-answering backend rejects at the deadline, not at the platform timeout', { timeout: 25000 }, async () => {
  const backend = await hangingBackend();
  try {
    const started = Date.now();
    const outcome = await Promise.race([
      serverRead(backend.url).then(() => ({ kind: 'resolved' }), (error) => ({ kind: 'rejected', error })),
      new Promise((resolve) => setTimeout(() => resolve({ kind: 'pending' }), SERVER_READ_DEADLINE_MS + 7200)),
    ]);
    const elapsed = Date.now() - started;
    assert.notEqual(outcome.kind, 'pending',
      `the read was still waiting after ${elapsed}ms against a ${SERVER_READ_DEADLINE_MS}ms deadline: the deadline is not bounding it`);
    assert.equal(outcome.kind, 'rejected', 'the read resolved: a hanging backend must not answer');
    assert.equal(outcome.error?.name, 'TimeoutError', `the abort must surface as a timeout, got ${outcome.error?.name}`);
    /* THE UPPER BOUND IS DELIBERATELY LOOSE. A timer that fires at 800ms can have its rejection
       delivered later on a busy box, and this suite already ran once on a 1-vCPU machine with two
       dev servers on it. The assertion is a range, not a point: it says the deadline bounded the
       read, not that the machine was idle. Eight seconds is still an order of magnitude below the
       platform timeout, and the control below rules out the socket being closed by anything else. */
    assert.ok(elapsed >= SERVER_READ_DEADLINE_MS - 100,
      `rejected after ${elapsed}ms: faster than the deadline means the fixture failed, not the deadline`);
    assert.ok(elapsed < SERVER_READ_DEADLINE_MS + 7200,
      `rejected after ${elapsed}ms against a ${SERVER_READ_DEADLINE_MS}ms deadline: the deadline is not bounding the read`);
  } finally {
    await backend.close();
  }
});

test('the same read without the helper is still waiting, so the result above is the deadline', { timeout: 20000 }, async () => {
  const backend = await hangingBackend();
  const controller = new AbortController();
  try {
    const pending = fetch(backend.url, { signal: controller.signal });
    const verdict = await Promise.race([
      pending.then(() => 'settled', () => 'settled'),
      new Promise((resolve) => setTimeout(() => resolve('pending'), 1500)),
    ]);
    assert.equal(verdict, 'pending', 'an un-signalled fetch must still be waiting on a hanging backend');
  } finally {
    controller.abort();
    await backend.close();
  }
});

test('the helper applies the deadline itself, and the cache dial is the caller\'s', { timeout: 25000 }, async () => {
  const realFetch = globalThis.fetch;
  const seen = [];
  globalThis.fetch = (url, init) => {
    seen.push({ url, init });
    return Promise.resolve(new Response('{}', { status: 200 }));
  };
  try {
    await serverRead('http://127.0.0.1:8000/api/cms/pages/x');
    await serverRead('http://127.0.0.1:8000/api/orgs/x', { revalidate: 60 });
    await serverReadNoStore('http://127.0.0.1:8000/api/search/x');

    assert.equal(seen.length, 3);
    for (const [index, call] of seen.entries()) {
      assert.ok(call.init?.signal instanceof AbortSignal, `call ${index} must carry a signal`);
    }
    /* The signal has to be the timeout one, not a caller's idle controller: it aborts on its
       own, with the timeout reason, without anyone calling abort(). */
    const signal = seen[0].init.signal;
    assert.equal(signal.aborted, false, 'the deadline must not be spent before the request runs');
    const aborted = await Promise.race([
      new Promise((resolve) => signal.addEventListener('abort', () => resolve(true), { once: true })),
      new Promise((resolve) => setTimeout(() => resolve(false), 5000)),
    ]);
    assert.equal(aborted, true, 'the signal never aborted on its own: it is not a timeout');
    assert.equal(signal.reason?.name, 'TimeoutError', 'the signal must abort as a timeout');
    assert.equal(seen[0].init.next.revalidate, SERVER_READ_REVALIDATE_S, 'the default dial is the site\'s five minutes');
    assert.equal(seen[1].init.next.revalidate, 60, 'a caller may move the dial: the portal routes keep their 60s');
    assert.equal(seen[2].init.cache, 'no-store', 'a read whose answer must be this render\'s caches nothing');
    assert.equal(seen[2].init.next, undefined, 'the no-store read carries no revalidate dial');
  } finally {
    globalThis.fetch = realFetch;
  }
});
