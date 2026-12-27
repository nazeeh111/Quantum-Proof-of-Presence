# Verifying an externally witnessed attempt history

The [registered job reader](jobs.md) takes an externally authenticated registration pin and current history digest. The optional [witness checker](../check_witness.py) verifies one way to supply this evidence. It requires a pinned Ed25519 public key, an independently approved registration digest and a fresh 32-byte challenge from the relying party. It verifies a signed statement for each event and replays every completed raw prefix using the registered format's independent checker.

A result contains the enclosed regions and times, job and per-attempt risk denominators, source, assumptions, key fingerprint, checkpoint digest and the external trust requirements. A valid signature authenticates a statement relative to the trusted key. It cannot establish the statement's truth.

## Try the complete control

Use Python 3.12 with `cryptography` installed. The tested version is 51.0.1. The basic verifier and checker require no signature package.

~~~sh
python3 -I scripts/witness_demo.py
~~~

This creates synthetic time tags, an abandoned ordinal, a timeout and a crossing. A disposable in-memory key signs registration, each reservation before input, each closure, and the response to a checkpoint challenge. A separate Python process verifies all eight signatures and both completed attempts. The signature test also uses Node's built-in public-key API if Node is available. No private key is accepted by the checker or written by the demo.

This self-signed demo tests data flow only. Its local observer has neither independent custody nor durable state. A real deployment must use a separate protected witness. The program sends no data to a witness service.

For the original, completed, ordered-port, setting-pair, one-switch and variable-stake formats together install NumPy (tested with 2.3.5) and run `python3 -I scripts/witness_demo.py --variant all`. The last three examples have a single attempt and a four-signature history. Run `python3 -I scripts/witness_demo.py --variant stake` for a 5,403-slot scored region and six further settings. Check the entire recorded prefix, including these final six tags. The signed job result distinguishes the scored and observed enclosures. A losing final wager exhausts the job. Every format uses the original event grammar and an independently pinned template. A different plan version requires a new registration before the first input. See [decoder and capture requirements](jobs.md#ordered-replies-and-earlier-fragment-checks).

## Laboratory interface

1. The relying party authenticates and retains the witness public key and proposed registration digest outside the collector. Use a dedicated authorized key with a current authorization and revocation policy. Agree on the job identifier, clocks, attempt budget, calendar, evidence retention, common region and time window before the first reservation.
2. The witness confirms unique registration and issues the first receipt. For each ordinal it independently checks the current head and plan, persists the reservation, signs it and returns the receipt **before the source is armed**. Refuse a repeated or missing ordinal. A failed start still spends its reservation. Abandonment follows the controller's documented recovery protocol.
3. After the attempt the witness commits to the canonical closure, including its reservation and any certificate digest. It stores the closure durably before a later reservation. Reject an open attempt, an additional start after a crossing or a fork. Seal journal copies and source captures against changes during verification.
4. To audit the latest closed history the relying party generates a new unpredictable 32-byte value, for example with `secrets.token_hex(32)`, and sends it to the witness over the deployment's approved channel. The witness checks for pending activity and signs the **current** head in response. The challenge is bound to this request, checked for timeliness and consumed once by the relying party. A query is a separate final line in a snapshot. It does not advance the permanent sequence for a later attempt.
5. Use the witness key, registration pin and challenge from those independent sources. Never substitute values supplied with an untrusted evidence directory. The public key is 32 raw bytes encoded as 64 lowercase hexadecimal characters. The nonce and registration digest use the same text format.

~~~sh
python3 -I check_witness.py raw/job.json raw/events raw/witness.jsonl \
    --raw raw/originals --key "$witness_public_hex" --pin "$registered_digest" \
    --challenge "$expected_challenge" --require-crossing
~~~

The mandatory originals directory follows [the registered job layout](jobs.md). The verifier checks records through each stop. Later bytes in a source file do not become evidence. Omit `--require-crossing` to inspect a valid history with no crossing. The result separates the requested statement in `registered_claim` from a decision. A history with only aborts or timeouts returns `decision = "NO-CROSSING"` and `conditional_claim = null`. For positive-only consumers the Python function accepts `require_crossing=True`. The command is read-only. It cannot itself enforce nonce uniqueness, a time limit between challenge and response, key lifecycle, absence of later events, or a nonrollback registry. A saved challenge and journal allow retrospective signature verification only. A fresh response dates the signing action relative to the request, not the observations. See [RFC 9334, section 10.2](https://www.rfc-editor.org/rfc/rfc9334.html#section-10.2).

## Byte format

Use the existing compact canonical JSON serialization, lexicographically sorted keys, ASCII, no extra spaces, one LF at the end. One complete JSON object per journal line has exactly `event` and `signature`. Use pure Ed25519 as in [RFC 8032](https://www.rfc-editor.org/rfc/rfc8032.html#section-5.1), with the [cryptography public-key API](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/). The signature is 64 bytes represented by 128 lowercase hex characters. The exact signing input is `b"bell-job-witness/1\x00" + canonical(event)`. The LF inside that message is essential.

| Event field | Required value |
|---|---|
| `version` | `bell-job-witness/1` |
| `witness_key_sha256` | SHA-256 of the raw 32-byte witness public key |
| `registration_sha256` | SHA-256 of the canonical registration including LF |
| `previous_signed_sha256` | Digest of the complete preceding signed line including LF, null only at registration |
| `event` | `register`, then `reserve` and `close` in pairs, then one `checkpoint` |
| `attempt` | Zero at registration, one-based ordinal in each pair, final spent ordinal at checkpoint |
| `record_sha256` | Digest of the canonical registration, reservation or closure. The checkpoint repeats the last closure digest. |
| `challenge` | Null except at the final checkpoint, where it is the relying party's challenge |

All digests are lowercase SHA-256 hex. The witness must validate each underlying record and follow its own protected history. Blindly signing collector-provided bytes cannot establish the required chronology. The checker rebuilds the expected events from the supplied job before accepting signatures. It also checks the full history again against the signed closure digest, including the original raw prefixes. It never treats an authenticated timeout as a crossing.

## Statistical and physical scope

Requiring additional signatures may remove a result from the release set. It cannot add a crossing that the underlying job failed to earn. The [stopping and retry proof](soundness.md) still requires correct allocation, fresh settings and the stated conditional resource envelope. No part of the 2⁻⁶⁴ statistical allowance is assigned to signature security or witness failure. A deployment must justify key control, complete history, authenticated observations and the physical premises independently. Charge the witness round trips, persistence and final checks when reporting operational latency. The published local software timings did not include an external witness service.
