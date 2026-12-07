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

"""Tests for the deprecated ``qiskit_addon_pna`` import location.

Each import runs in a fresh interpreter, because a module only warns the first time it is imported,
and with Python's default warning filters, so that the tests check what a user actually sees.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

WARNING = "The `qiskit_addon_pna` import location is deprecated"


def _stderr_of(statement: str, cwd) -> str:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONWARNINGS"}
    result = subprocess.run(
        [sys.executable, "-c", statement],
        capture_output=True,
        text=True,
        check=True,
        cwd=cwd,
        env=env,
    )
    return result.stderr


@pytest.mark.parametrize(
    "statement",
    [
        "import qiskit_addon_pna",
        "from qiskit_addon_pna import generate_noise_mitigating_observable",
        "import qiskit_addon_pna.pna",
        "from qiskit_addon_pna.pna import generate_noise_mitigating_observable",
    ],
)
def test_old_import_location_warns(statement, tmp_path):
    """Importing from the old location shows a single warning naming the new one."""
    stderr = _stderr_of(statement, tmp_path)
    assert stderr.count("DeprecationWarning") == 1, stderr
    assert WARNING in stderr
    assert "`qiskit_pna`" in stderr
    # The warning is attributed to the importing code, not to this package.
    assert all(line.startswith("<string>:1:") for line in stderr.splitlines() if "Warning" in line)


def test_old_import_location_aliases_new_one(tmp_path):
    """The old location exposes the very same objects as the new one."""
    statement = (
        "import qiskit_addon_pna, qiskit_addon_pna.pna, qiskit_pna, qiskit_pna.pna\n"
        "assert qiskit_addon_pna.pna is qiskit_pna.pna\n"
        "assert (\n"
        "    qiskit_addon_pna.generate_noise_mitigating_observable\n"
        "    is qiskit_pna.generate_noise_mitigating_observable\n"
        ")\n"
        "from qiskit_addon_pna.pna import _keep_k_largest\n"
        "assert _keep_k_largest is qiskit_pna.pna._keep_k_largest\n"
    )
    _stderr_of(statement, tmp_path)


def test_new_import_location_does_not_warn(tmp_path):
    """Importing the renamed package shows no deprecation warning."""
    stderr = _stderr_of("import qiskit_pna", tmp_path)
    assert "DeprecationWarning" not in stderr, stderr
