"""Deprecated alias of baric.s2_change, kept so that existing commands keep working.

    python -m baric.s2_burn ...   # same as python -m baric.s2_change ...

SR: Zastareli alias za baric.s2_change, zadržan da postojeće komande i dalje rade.
"""

from baric.s2_change import *  # noqa: F401,F403
from baric.s2_change import main

if __name__ == "__main__":
    main()
