"""D-127: market's era-dependent features leave its served set; the other targets keep theirs."""
from __future__ import annotations

from trial_pos.services import training_design as D
from trial_pos.services import trial_features as F

DROPPED_BY_D127 = 22          # the count the owner's run printed (D-127 RESULT)


def test_the_list_names_real_served_features():
    served = {s.name for s in F.served(F.build_specs([]), True)}
    listed = D.ERA_DEPENDENT_FEATURES[F.TARGET_MARKET]
    assert len(listed) == DROPPED_BY_D127
    assert listed <= served, sorted(listed - served)


def test_only_market_loses_them():
    specs = F.served(F.build_specs([]), True)
    kept = D.without_era_dependent(F.TARGET_MARKET, specs)
    assert not {s.name for s in kept} & D.ERA_DEPENDENT_FEATURES[F.TARGET_MARKET]
    assert len(kept) == len(specs) - DROPPED_BY_D127
    for target in (F.TARGET_ENDPOINT_MET, F.TARGET_ADVANCEMENT):
        assert D.without_era_dependent(target, specs) == tuple(specs)
