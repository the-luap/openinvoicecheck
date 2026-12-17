# Technical review

The [five-page review](Technical-review.pdf) describes the decision model, account changes, trust boundaries, architecture and ten test cases. The examples use synthetic findings. They require no bank, mailbox or ERP access.

## Reproduce the results

Run from the repository root with Python 3.10 or later. These three commands use the standard library.

```sh
python3 -B -m checks.review_cases
python3 -B -m unittest -v tests.test_policy
python3 -B -m checks.matrix
```

The first command prints the ten cases on page 5 and a comparison between two drafts. Only draft A has a matching callback. Reusing the same unscoped flag would incorrectly allow B to advance. The second runs the policy tests. The third checks 6,000 combinations of delivery channel, account history, bank response, ITP status and four Boolean findings. Counts describe the chosen inputs. They cannot estimate fraud rates or detection accuracy.

## Optional signature examples

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-checks.txt
.venv/bin/python -B -m checks.itp_vectors
```

On Windows use `.venv\Scripts\python.exe`. The EUR and JPY examples exercise digests and Ed25519 signatures using public test keys from [ITP Core -00, Appendix C](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#appendix-C). They cover two specific fixtures. The [pilot integration tests](../../oic/quality/test_itp.py) have a separate scope.

## Questions for reviewers

- Which business case produces the wrong route? Include the input, observed result and expected result.
- Which apparently independent findings might share a single source?
- Where could the payment draft change after review, including imports and manual bank entry?
- What benefit would remain without ITP? Which unnecessary holds or integration costs would prevent adoption?

The original reference model is preserved at `v0.1.0`. [Reference cases](../../checks/review_cases.py) use the same [policy](../../oic/policy.py) as the application. The [design guide](../ITP-design.md) distinguishes the reference model from implemented integrations.
