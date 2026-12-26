"""Is 0.618 special? The same bounce rule at other levels."""
from rules import BUY, retrace, rule


@rule("Bounce at 0.500", "Falls through 50% of the rise", BUY, 7)
def level_500(t): return retrace(t, 0.500)


@rule("Bounce at 0.550", "Falls through 55% of the rise", BUY, 7)
def level_550(t): return retrace(t, 0.550)


@rule("Bounce at 0.618", "Falls through 61.8% of the rise", BUY, 7)
def level_618(t): return retrace(t, 0.618)


@rule("Bounce at 0.680", "Falls through 68% of the rise", BUY, 7)
def level_680(t): return retrace(t, 0.680)


@rule("Bounce at 0.740", "Falls through 74% of the rise", BUY, 7)
def level_740(t): return retrace(t, 0.740)
