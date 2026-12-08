# qiskit-addon-pna has been renamed to qiskit-pna

The `qiskit-addon-pna` package has been renamed to [`qiskit-pna`](https://pypi.org/project/qiskit-pna/),
and its import name has changed from `qiskit_addon_pna` to `qiskit_pna`.

This final release of `qiskit-addon-pna` only depends on `qiskit-pna`, so that upgrading
`qiskit-addon-pna` installs the renamed package. No further releases will be made under this name.

To migrate:

1. Replace `qiskit-addon-pna` with `qiskit-pna` in your project dependencies:

   ```bash
   pip uninstall qiskit-addon-pna
   pip install qiskit-pna
   ```

2. Update your imports:

   - `qiskit_addon_pna` -> `qiskit_pna`
   - `qiskit_addon_pna.pna` -> `qiskit_pna.pna`

The `qiskit_addon_pna` import name still works for now through a deprecated alias, but it emits a
`DeprecationWarning` and will be removed in a future release.

- Source code: https://github.com/Qiskit/qiskit-pna
- Documentation: https://qiskit.github.io/qiskit-pna/
