# This code is a Qiskit project.
#
# (C) Copyright IBM 2026.
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""Deprecated alias of the :mod:`qiskit_pna` package.

The ``qiskit-addon-pna`` package has been renamed to ``qiskit-pna``, and its import location has
changed from ``qiskit_addon_pna`` to ``qiskit_pna``. This module only exists so that existing code
keeps working; it will be removed in a future release.
"""

import sys
from warnings import warn

from qiskit_pna import generate_noise_mitigating_observable, pna

__all__ = ["generate_noise_mitigating_observable"]

# Make ``qiskit_addon_pna.pna`` the very same module object as ``qiskit_pna.pna``, so that
# ``from qiskit_addon_pna.pna import ...`` keeps working without duplicating any module state.
sys.modules[f"{__name__}.pna"] = pna

# `stacklevel=2` attributes the warning to the code importing this package (the import machinery's
# own frames are skipped), so Python's default filters show it to users. With `stacklevel=1`, it
# would be attributed to this module and hidden by the default `DeprecationWarning` filter.
warn(
    "The `qiskit_addon_pna` import location is deprecated and will be removed in a future release. "
    "The qiskit-addon-pna package has been renamed to qiskit-pna; import from `qiskit_pna` instead.",
    category=DeprecationWarning,
    stacklevel=2,
)
