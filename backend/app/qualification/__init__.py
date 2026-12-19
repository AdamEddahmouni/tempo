"""W7 integrated model-assisted qualification tooling (offline-testable).

This package never calls a model provider on its own. It provides:

* ``pricing`` / ``catalog`` - the price table, allowed models and stage estimates;
* ``ledger`` - audit of the Adaption usage ledger with an unknown-cost ceiling;
* ``preflight`` - refuse unsafe or accidental paid configurations;
* ``gate`` - evaluate W4 run reports and cross-run comparisons against criteria;
* ``dev_runner`` - a W7-owned dev/showcase runner over W4's evaluation code that
  can also drive the live single-prompt baseline (W4's CLI only allows its mock);
* ``cli`` - the ``python -m app.qualification.cli`` entry point.
"""

QUALIFICATION_VERSION = "w7_integrated_qualification_v1"

__all__ = ["QUALIFICATION_VERSION"]
