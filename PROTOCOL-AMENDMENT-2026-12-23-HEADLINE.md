# Advisory-level headline clarification, 2026-12-23

A5 records outcomes for each advisory and package pair. The main A6 share and A9 decision count use unique advisory IDs: an advisory enters the denominator if it has at least one eligible pair, and its direction is the union of those pairs. Pair counts and pair shares remain supporting results under the denominator stated in PROTOCOL.md. This resolves the distinction between the pair-level A5 definition and the advisory-level wording of A6 and A9.

For the package bootstrap of the advisory-level share, assign each advisory to its lexicographically first eligible project after name normalization. Resample those projects with replacement and carry all of their assigned advisories in each draw. The assignment does not use outcomes. The same approach is used by direction and for the estimate excluding bulk-dependent pairs, after eligible pairs have been filtered and advisory directions recomputed.

This clarification is fixed before verdict calculation. It changes no source pin, time cutoff, eligibility rule, decision threshold or code-evidence rule.
