"""Überprüft 6.000 Zustandskombinationen. Ausführung im Projekt mit python3 -m checks.matrix."""
from collections import Counter
from dataclasses import replace
from itertools import product
import unittest

from oic.policy import Account, Bank, Check, Facts, ITP, Route, evaluate


class Matrix(unittest.TestCase):
    def test_decisions(self):
        counts = Counter()
        base = Facts(supplier=Check.PASS, business=Check.PASS, consistency=Check.PASS,
                     unique=Check.PASS, direct=Check.PASS)
        booleans = (False, True)
        for ch, account, bank, itp, required, contract, call, proof in product(
            Check, Account, Bank, ITP, booleans, booleans, booleans, booleans
        ):
            f = replace(base, channel=ch, account=account, bank=bank, itp=itp,
                        require_itp=required, contract_account=contract, callback=call,
                        attested_account=proof)
            route = evaluate(f).route
            counts[route.value] += 1
            if route not in (Route.FIRST, Route.NORMAL):
                continue
            with self.subTest(facts=f):
                self.assertIs(bank, Bank.MATCH)
                self.assertIn(itp, (ITP.ABSENT, ITP.VERIFIED))
                self.assertTrue(not required or itp is ITP.VERIFIED)
                self.assertIsNot(ch, Check.CONFLICT)
                self.assertTrue(ch is Check.PASS or itp is ITP.VERIFIED or call)
                if route is Route.NORMAL:
                    self.assertIs(account, Account.ESTABLISHED)
                else:
                    self.assertIn(account, (Account.FIRST, Account.CHANGED))
                    if account is Account.FIRST:
                        self.assertTrue(call or contract or (proof and itp is ITP.VERIFIED))
                    else:
                        self.assertTrue(call)
                for name in ('business', 'supplier', 'unique', 'direct', 'consistency'):
                    conflict = replace(f, **{name: Check.CONFLICT})
                    unknown = replace(f, **{name: Check.UNKNOWN})
                    self.assertIs(evaluate(conflict).route, Route.STOP)
                    self.assertIs(evaluate(unknown).route, Route.REVIEW)
        self.assertEqual(sum(counts.values()), 6000)
        # Regression für diese feste Auswahl, keine Schätzung realer Anteile.
        self.assertEqual(dict(counts), {
            'SPERRE': 4336, 'KLAERUNG': 1573, 'VIER_AUGEN': 53, 'REGELPROZESS': 38
        })
        print("6.000 Kombinationen geprüft.", dict(counts))


if __name__ == '__main__':
    unittest.main()
