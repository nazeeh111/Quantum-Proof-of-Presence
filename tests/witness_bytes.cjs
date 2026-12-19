/* Signature interoperability for the eight-line control. The standalone job
   and witness checkers handle the recording and registration semantics. */
"use strict";
const fs = require("node:fs");
const assert = require("node:assert/strict");
const { createHash, createPublicKey, verify } = require("node:crypto");
const [file, pub, challenge] = process.argv.slice(2);
const raw = Buffer.from(pub, "hex");
assert.equal(raw.length, 32);
const key = createPublicKey({
  format: "jwk",
  key: { kty: "OKP", crv: "Ed25519", x: raw.toString("base64url") },
});
const sha = (str) => createHash("sha256").update(str).digest("hex");
const lines = fs.readFileSync(file, "ascii").split("\n");
assert.equal(lines.pop(), "");
assert.equal(lines.length, 8);
let before = null;
for (let i = 0; i < lines.length; i++) {
  const { event, signature } = JSON.parse(lines[i]);
  assert.equal(event.previous_signed_sha256, before);
  assert.equal(event.witness_key_sha256, sha(raw));
  assert.equal(event.challenge, i === 7 ? challenge : null);
  const canonical = JSON.stringify(event, Object.keys(event).sort()) + "\n";
  const message = Buffer.from("bell-job-witness/1\0" + canonical, "ascii");
  assert.equal(verify(null, message, key, Buffer.from(signature, "hex")), true);
  before = sha(lines[i] + "\n");
}
