# Contributing

Start with a reproducible scenario and seed. Run `python -m unittest discover -s tests -v`. For simulation changes, add a test for causality, state invariants and save/restore. For new rules, document where they run in the daily phase order. Keep core free of mandatory third-party runtime packages. Do not add proprietary source/assets, secrets or customer data.

Submit a focused PR with rationale, tests/results, limitations and relevant attribution. Contributors must have rights to submit their changes under Apache-2.0. AI-assisted contributions should be independently reviewed and disclose material AI assistance. No large speculative feature dump without an issue and design discussion.

Be respectful; critique the work, not the person. Maintainers may close spam, harassment or irrelevant issues. Security issues: see SECURITY.md.
