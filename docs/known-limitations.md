# Known Limitations — KARMA AI

1. **Synthetic Demo Protocol Active:** Official organizer-issued EY Techathon 7.0 Challenge II task pack materials are not included in the public PDF. Development and initial validation use a clearly labeled synthetic protocol (`source_type: synthetic`).
2. **External AI Provider Dependency:** Live Indian-language ASR/TTS/VLM extraction accuracy and latency depend on configured provider keys (e.g., Gemini, Sarvam, Bhashini, Whisper). When offline or unconfigured, cloud inference pauses gracefully and preserves local evidence.
3. **Offline Capability Scope:** Local storage (`IndexedDB`) preserves task instructions, captured photos, audio recordings, and observations offline, but cloud ASR/VLM extraction and cross-device sync require network connectivity.
4. **Tamper-Evident Audit vs Hardware Immutability:** `audit_events` uses SHA-256 hash chaining to detect tampering; it is tamper-evident in PostgreSQL rather than hardware WORM immutable storage.
5. **Hash Verification Scope:** SHA-256 hashes on evidence and dossier snapshots verify byte-level integrity since capture, not independent physical truth of an observation.
6. **Language Evaluation Scope:** Initial support targets Bengali, Hindi, Odia, English, and their code-mixed combinations. Other languages are not claimed without benchmark verification.
