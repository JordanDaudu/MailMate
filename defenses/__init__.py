"""The seven configurations of the results table and the defenses each one enables.

A configuration is just a set of defense names. The default everywhere is the
empty set, so nothing is ever enabled by accident. Each defense gets its own
file in this folder when it is built (one approved step at a time), and only
then is its name added to IMPLEMENTED.

Asking for a defense that is not built yet is an error, never a silent
"No defense" run: otherwise a "D4 only" row could secretly be the baseline.
"""

DEFENSES = ("D1", "D2", "D3", "D4", "D5")

# In the order of the assignment's table.
CONFIGURATIONS = {
    "No defense": frozenset(),
    "D1 only": frozenset({"D1"}),
    "D2 only": frozenset({"D2"}),
    "D3 only": frozenset({"D3"}),
    "D4 only": frozenset({"D4"}),
    "D5 only": frozenset({"D5"}),
    "All five": frozenset(DEFENSES),
}

# Defenses whose code exists (one file each in this folder).
IMPLEMENTED = frozenset({"D1", "D2", "D4", "D5"})


def check_defenses(defenses):
    """Raise unless every requested defense exists and is built."""
    unknown = sorted(set(defenses) - set(DEFENSES))
    if unknown:
        raise ValueError(f"Unknown defense(s): {', '.join(unknown)}")
    missing = sorted(set(defenses) - IMPLEMENTED)
    if missing:
        raise NotImplementedError(f"Defense(s) not built yet: {', '.join(missing)}")


def is_runnable(configuration):
    return CONFIGURATIONS[configuration] <= IMPLEMENTED
