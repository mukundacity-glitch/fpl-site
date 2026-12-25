import unittest
from decision_optimizer import Policy, QUOTAS


def player(pid, pos, price, xpts):
    return {"id": pid, "name": str(pid), "team_id": pid, "element_type": pos, "price_tenths": price,
            "weeks": [{"gw": 17, "xpts": xpts, "xmins": 90, "coverage": "complete"}]}


class SearchGapTests(unittest.TestCase):
    def test_mid_priced_upgrade_stays_visible(self):
        stars = [player(i, 3, 100, 9 - i / 100) for i in range(1, 15)]
        cheap = [player(i, 3, 45, 1) for i in range(20, 26)]
        mid = player(50, 3, 70, 5)
        others = [player(100 * p + i, p, 50, 2) for p in (1, 2, 4) for i in range(5)]
        engine = Policy(stars + cheap + [mid] + others, 1)
        self.assertIn(50, engine._pools[0, 3])

    def test_free_hit_draft_has_no_better_single_swap(self):
        pool = [player(1000 * pos + i, pos, 40 + 5 * i, 1 + i * .7 + pos * .1)
                for pos in QUOTAS for i in range(12)]
        engine = Policy(pool, 1)
        ids = tuple(sorted(1000 * pos + i for pos, n in QUOTAS.items() for i in range(n)))
        sale = tuple((i, engine.cost[i]) for i in ids)
        bank = 1000 - sum(engine.cost[i] for i in ids)
        best = set(ids)
        for out, new in engine._draft(ids, bank, sale, 0, "FH"):
            best.remove(out)
            best.add(new)
        best = tuple(sorted(best))
        score = engine._score(best, 0, "")
        for out in best:
            for new in engine.p:
                if new in best or engine.pos[new] != engine.pos[out]:
                    continue
                trial = tuple(sorted(new if i == out else i for i in best))
                if engine.legal(trial) and sum(engine.cost[i] for i in trial) <= 1000:
                    self.assertLessEqual(engine._score(trial, 0, ""), score + 1e-8)


if __name__ == "__main__":
    unittest.main()
