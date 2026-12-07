# This code is a Qiskit project.
#
# (C) Copyright IBM 2025.
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""Tests for the noise learning utils module."""

import unittest

import numpy as np
from qiskit.circuit import QuantumCircuit
from qiskit.quantum_info import Operator, Pauli, PauliLindbladMap
from qiskit_aer.noise.errors import PauliLindbladError
from qiskit_pna.pna import (
    _inject_learned_noise_to_boxed_circuit,
    _pauli_lindblad_map_to_layer_error,
)
from samplomatic.annotations import InjectNoise, Twirl
from samplomatic.transpiler import generate_boxing_pass_manager
from samplomatic.utils import find_unique_box_instructions, get_annotation


class TestNoiseInjection(unittest.TestCase):
    def setUp(self):
        self.refs_to_noise_models_left_dressing = {}
        self.refs_to_noise_models_right_dressing = {}
        num_qubits = 4
        qubits = np.arange(num_qubits)

        # create pauli lindblad noise maps
        self.pl = PauliLindbladMap.from_list(
            [
                ("IIIX", 0.1),
                ("IIXI", 0.11),
                ("IZII", 0.2),
                ("ZIII", 0.21),
                ("XZII", 0.3),
                ("IIXZ", 0.31),
                ("IXZI", 0.32),
            ],
            num_qubits=num_qubits,
        )

        # get pauli lindblad error instructions
        pl_qubits_01_23 = PauliLindbladMap.from_list(
            [("IIYX", 0.01), ("YXII", 0.23)], num_qubits=num_qubits
        )
        pl_qubits_12 = PauliLindbladMap.from_list([("ZY", 0.12)], num_qubits=2)
        ple_01_23 = _pauli_lindblad_map_to_layer_error(pl_qubits_01_23)
        ple_12 = _pauli_lindblad_map_to_layer_error(pl_qubits_12)

        #################   LEFT DRESSING   #################
        # left dressed manually boxed circuit
        self.manually_boxed_circuit_left_dressed = QuantumCircuit(num_qubits)
        with self.manually_boxed_circuit_left_dressed.box(
            [Twirl(dressing="left"), InjectNoise(ref="r0", modifier_ref="r0")]
        ):
            self.manually_boxed_circuit_left_dressed.rx(3 * np.pi / 8, 0)
            self.manually_boxed_circuit_left_dressed.sdg(0)
            self.manually_boxed_circuit_left_dressed.rx(3 * np.pi / 8, 1)
            self.manually_boxed_circuit_left_dressed.sdg(1)
            self.manually_boxed_circuit_left_dressed.cz(0, 1)
            self.manually_boxed_circuit_left_dressed.rx(3 * np.pi / 8, 2)
            self.manually_boxed_circuit_left_dressed.sdg(2)
            self.manually_boxed_circuit_left_dressed.rx(3 * np.pi / 8, 3)
            self.manually_boxed_circuit_left_dressed.sdg(3)
            self.manually_boxed_circuit_left_dressed.cz(2, 3)

        with self.manually_boxed_circuit_left_dressed.box(
            [Twirl(dressing="left"), InjectNoise(ref="r1", modifier_ref="r1")]
        ):
            self.manually_boxed_circuit_left_dressed.rx(3 * np.pi / 8, 1)
            self.manually_boxed_circuit_left_dressed.sdg(1)
            self.manually_boxed_circuit_left_dressed.rx(3 * np.pi / 8, 2)
            self.manually_boxed_circuit_left_dressed.sdg(2)
            self.manually_boxed_circuit_left_dressed.cz(1, 2)

        # get unique instructions
        unique_instructions_left = find_unique_box_instructions(
            self.manually_boxed_circuit_left_dressed, undress_boxes=True, normalize_annotations=None
        )
        self.assertEqual(len(unique_instructions_left), 2)

        # expected left dressed noisy (before) circuit
        self.noisy_before_circuit_left_dressed = QuantumCircuit(num_qubits)
        qargs = self.noisy_before_circuit_left_dressed.qubits
        self.noisy_before_circuit_left_dressed.rx(3 * np.pi / 8, qubits)
        self.noisy_before_circuit_left_dressed.sdg(qubits)
        self.noisy_before_circuit_left_dressed.append(ple_01_23, qargs=qargs)
        self.noisy_before_circuit_left_dressed.cz(0, 1)
        self.noisy_before_circuit_left_dressed.cz(2, 3)
        self.noisy_before_circuit_left_dressed.rx(3 * np.pi / 8, qubits[1:3])
        self.noisy_before_circuit_left_dressed.sdg(qubits[1:3])
        self.noisy_before_circuit_left_dressed.append(ple_12, qargs=qargs[1:3])
        self.noisy_before_circuit_left_dressed.cz(1, 2)

        # expected left dressed noisy (after) circuit
        self.noisy_after_circuit_left_dressed = QuantumCircuit(num_qubits)
        qargs = self.noisy_after_circuit_left_dressed.qubits
        self.noisy_after_circuit_left_dressed.rx(3 * np.pi / 8, qubits)
        self.noisy_after_circuit_left_dressed.sdg(qubits)
        self.noisy_after_circuit_left_dressed.cz(0, 1)
        self.noisy_after_circuit_left_dressed.cz(2, 3)
        self.noisy_after_circuit_left_dressed.append(ple_01_23, qargs=qargs)
        self.noisy_after_circuit_left_dressed.rx(3 * np.pi / 8, qubits[1:3])
        self.noisy_after_circuit_left_dressed.sdg(qubits[1:3])
        self.noisy_after_circuit_left_dressed.cz(1, 2)
        self.noisy_after_circuit_left_dressed.append(ple_12, qargs=qargs[1:3])

        # map inject noise refs to pauli lindblad maps
        self.refs_to_noise_models_left_dressing[
            unique_instructions_left[0].operation.annotations[1].ref
        ] = pl_qubits_01_23
        self.refs_to_noise_models_left_dressing[
            unique_instructions_left[1].operation.annotations[1].ref
        ] = pl_qubits_12
        self.assertEqual(len(self.refs_to_noise_models_left_dressing), 2)

        #################   RIGHT DRESSING   #################
        # right dressed manually boxed circuit
        self.manually_boxed_circuit_right_dressed = QuantumCircuit(num_qubits)
        with self.manually_boxed_circuit_right_dressed.box(
            [Twirl(dressing="right"), InjectNoise(ref="r0", modifier_ref="r0")]
        ):
            self.manually_boxed_circuit_right_dressed.cz(0, 1)
            self.manually_boxed_circuit_right_dressed.rx(3 * np.pi / 8, 0)
            self.manually_boxed_circuit_right_dressed.sdg(0)
            self.manually_boxed_circuit_right_dressed.rx(3 * np.pi / 8, 1)
            self.manually_boxed_circuit_right_dressed.sdg(1)
            self.manually_boxed_circuit_right_dressed.cz(2, 3)
            self.manually_boxed_circuit_right_dressed.rx(3 * np.pi / 8, 2)
            self.manually_boxed_circuit_right_dressed.sdg(2)
            self.manually_boxed_circuit_right_dressed.rx(3 * np.pi / 8, 3)
            self.manually_boxed_circuit_right_dressed.sdg(3)

        with self.manually_boxed_circuit_right_dressed.box(
            [Twirl(dressing="right"), InjectNoise(ref="r1", modifier_ref="r1")]
        ):
            self.manually_boxed_circuit_right_dressed.cz(1, 2)
            self.manually_boxed_circuit_right_dressed.rx(3 * np.pi / 8, 1)
            self.manually_boxed_circuit_right_dressed.sdg(1)
            self.manually_boxed_circuit_right_dressed.rx(3 * np.pi / 8, 2)
            self.manually_boxed_circuit_right_dressed.sdg(2)

        # get unique instructions
        unique_instructions_right = find_unique_box_instructions(
            self.manually_boxed_circuit_right_dressed,
            undress_boxes=True,
            normalize_annotations=None,
        )
        self.assertEqual(len(unique_instructions_right), 2)

        # overwrite old map with new one
        self.refs_to_noise_models_right_dressing[
            unique_instructions_right[0].operation.annotations[1].ref
        ] = pl_qubits_01_23
        self.refs_to_noise_models_right_dressing[
            unique_instructions_right[1].operation.annotations[1].ref
        ] = pl_qubits_12
        self.assertEqual(len(self.refs_to_noise_models_right_dressing), 2)

        # expected right dressed noisy (before) circuit
        self.noisy_before_circuit_right_dressed = QuantumCircuit(num_qubits)
        qargs = self.noisy_before_circuit_right_dressed.qubits
        self.noisy_before_circuit_right_dressed.append(ple_01_23, qargs=qargs)
        self.noisy_before_circuit_right_dressed.cz(0, 1)
        self.noisy_before_circuit_right_dressed.cz(2, 3)
        self.noisy_before_circuit_right_dressed.rx(3 * np.pi / 8, qubits)
        self.noisy_before_circuit_right_dressed.sdg(qubits)
        self.noisy_before_circuit_right_dressed.append(ple_12, qargs=qargs[1:3])
        self.noisy_before_circuit_right_dressed.cz(1, 2)
        self.noisy_before_circuit_right_dressed.rx(3 * np.pi / 8, qubits[1:3])
        self.noisy_before_circuit_right_dressed.sdg(qubits[1:3])

        # expected right dressed noisy (after) circuit
        self.noisy_after_circuit_right_dressed = QuantumCircuit(num_qubits)
        qargs = self.noisy_after_circuit_right_dressed.qubits
        self.noisy_after_circuit_right_dressed.cz(0, 1)
        self.noisy_after_circuit_right_dressed.cz(2, 3)
        self.noisy_after_circuit_right_dressed.append(ple_01_23, qargs=qargs)
        self.noisy_after_circuit_right_dressed.rx(3 * np.pi / 8, qubits)
        self.noisy_after_circuit_right_dressed.sdg(qubits)
        self.noisy_after_circuit_right_dressed.cz(1, 2)
        self.noisy_after_circuit_right_dressed.append(ple_12, qargs=qargs[1:3])
        self.noisy_after_circuit_right_dressed.rx(3 * np.pi / 8, qubits[1:3])
        self.noisy_after_circuit_right_dressed.sdg(qubits[1:3])

    def test_manual_boxed_circuit_is_set_correctly(self):
        """[SANITY CHECK] Check that the manually boxed circuit is set correctly by
        comparing it to Samplomatic's boxing pass manager.
        """
        # left dressed circuit
        circuit_left_dressed = QuantumCircuit(4)
        circuit_left_dressed.rx(3 * np.pi / 8, [0, 1, 2, 3])
        circuit_left_dressed.sdg([0, 1, 2, 3])
        circuit_left_dressed.cz(0, 1)
        circuit_left_dressed.cz(2, 3)
        circuit_left_dressed.rx(3 * np.pi / 8, [1, 2])
        circuit_left_dressed.sdg([1, 2])
        circuit_left_dressed.cz(1, 2)

        # box the circuit
        pm = generate_boxing_pass_manager(
            enable_gates=True,
            enable_measures=False,
            measure_annotations="all",
            twirling_strategy="active",
            inject_noise_targets="gates",
            inject_noise_strategy="uniform_modification",
        )
        boxed_circuit_left_dressed = pm.run(circuit_left_dressed)
        boxed_circuit_left_dressed.data.pop()  # remove final empty box by undoing AddTerminalRightDressedBoxes

        # Samplomatic is free to choose the noise references and the order of the qubits and of the
        # commuting gates in each box, so compare what the boxes do rather than how they are stored.
        expected = self.manually_boxed_circuit_left_dressed
        self.assertEqual(len(boxed_circuit_left_dressed.data), len(expected.data))
        refs = set()
        for actual_inst, expected_inst in zip(
            boxed_circuit_left_dressed.data, expected.data, strict=True
        ):
            self.assertEqual(actual_inst.operation.name, "box")
            unboxed = []
            for circuit, inst in (
                (boxed_circuit_left_dressed, actual_inst),
                (expected, expected_inst),
            ):
                qubits = [circuit.find_bit(qubit).index for qubit in inst.qubits]
                unboxed.append(QuantumCircuit(circuit.num_qubits))
                unboxed[-1].compose(inst.operation.body, qubits=qubits, inplace=True)
            self.assertEqual(Operator(unboxed[0]), Operator(unboxed[1]))

            self.assertEqual(
                get_annotation(actual_inst.operation, Twirl),
                get_annotation(expected_inst.operation, Twirl),
            )
            inject_noise = get_annotation(actual_inst.operation, InjectNoise)
            self.assertEqual(inject_noise.ref, inject_noise.modifier_ref)
            refs.add(inject_noise.ref)
        self.assertEqual(len(refs), len(expected.data))

    def test_pauli_lindblad_map_to_layer_error(self):
        pl_sparse_list = [
            ("X", [0], 0.1),
            ("X", [1], 0.11),
            ("Z", [2], 0.2),
            ("Z", [3], 0.21),
            ("ZX", [2, 3], 0.3),
            ("ZX", [0, 1], 0.31),
            ("ZX", [1, 2], 0.32),
        ]
        self.assertEqual(self.pl.to_sparse_list(), pl_sparse_list)

        ple = _pauli_lindblad_map_to_layer_error(self.pl)
        ple_expected = PauliLindbladError(
            generators=[
                Pauli("IIIX"),
                Pauli("IIXI"),
                Pauli("IZII"),
                Pauli("ZIII"),
                Pauli("XZII"),
                Pauli("IIXZ"),
                Pauli("IXZI"),
            ],
            rates=[0.1, 0.11, 0.2, 0.21, 0.3, 0.31, 0.32],
        )
        self.assertEqual(ple, ple_expected)

    def test_inject_learned_noise_to_boxed_circuit(self):
        ### test noise injection to a circuit with only left dressed boxes
        # inject BEFORE 2q layers
        noisy_before_circuit = _inject_learned_noise_to_boxed_circuit(
            self.manually_boxed_circuit_left_dressed,
            self.refs_to_noise_models_left_dressing,
            inject_noise_before=True,
        )
        self.assertEqual(noisy_before_circuit, self.noisy_before_circuit_left_dressed)

        # inject AFTER 2q layers
        noisy_after_circuit = _inject_learned_noise_to_boxed_circuit(
            self.manually_boxed_circuit_left_dressed,
            self.refs_to_noise_models_left_dressing,
            inject_noise_before=False,
        )
        self.assertEqual(noisy_after_circuit, self.noisy_after_circuit_left_dressed)

        ### test noise injection to a circuit with only right dressed boxes
        # inject BEFORE 2q layers
        noisy_before_circuit = _inject_learned_noise_to_boxed_circuit(
            self.manually_boxed_circuit_right_dressed,
            self.refs_to_noise_models_right_dressing,
            inject_noise_before=True,
        )
        self.assertEqual(noisy_before_circuit, self.noisy_before_circuit_right_dressed)

        # inject AFTER 2q layers
        noisy_after_circuit = _inject_learned_noise_to_boxed_circuit(
            self.manually_boxed_circuit_right_dressed,
            self.refs_to_noise_models_right_dressing,
            inject_noise_before=False,
        )
        self.assertEqual(noisy_after_circuit, self.noisy_after_circuit_right_dressed)

    def test_inject_learned_noise_default_reads_annotation_site(self):
        # With inject_noise_before=None (default), each layer's noise is placed according to that
        # box's InjectNoise.site.  Sites are set explicitly here (not relying on the InjectNoise
        # default, which varies by samplomatic version), and the same left-dressed body structure
        # as the fixtures is used so the results match the "before"/"after" expected circuits.
        def left_dressed_boxed(site):
            circuit = QuantumCircuit(4)
            with circuit.box(
                [Twirl(dressing="left"), InjectNoise(ref="r0", modifier_ref="r0", site=site)]
            ):
                circuit.rx(3 * np.pi / 8, 0)
                circuit.sdg(0)
                circuit.rx(3 * np.pi / 8, 1)
                circuit.sdg(1)
                circuit.cz(0, 1)
                circuit.rx(3 * np.pi / 8, 2)
                circuit.sdg(2)
                circuit.rx(3 * np.pi / 8, 3)
                circuit.sdg(3)
                circuit.cz(2, 3)
            with circuit.box(
                [Twirl(dressing="left"), InjectNoise(ref="r1", modifier_ref="r1", site=site)]
            ):
                circuit.rx(3 * np.pi / 8, 1)
                circuit.sdg(1)
                circuit.rx(3 * np.pi / 8, 2)
                circuit.sdg(2)
                circuit.cz(1, 2)
            return circuit

        # site="before" -> default places noise before the 2q content
        self.assertEqual(
            _inject_learned_noise_to_boxed_circuit(
                left_dressed_boxed("before"), self.refs_to_noise_models_left_dressing
            ),
            self.noisy_before_circuit_left_dressed,
        )
        # site="after" -> default places noise after the 2q content
        self.assertEqual(
            _inject_learned_noise_to_boxed_circuit(
                left_dressed_boxed("after"), self.refs_to_noise_models_left_dressing
            ),
            self.noisy_after_circuit_left_dressed,
        )

    def test_inject_learned_noise_raises_without_twirl(self):
        # A noisy box must carry a Twirl annotation, otherwise its dressing side is undefined.
        circuit = QuantumCircuit(2)
        with circuit.box([InjectNoise(ref="r0", modifier_ref="r0")]):
            circuit.cz(0, 1)
        with self.assertRaises(ValueError):
            _inject_learned_noise_to_boxed_circuit(
                circuit,
                {"r0": PauliLindbladMap.from_list([("ZZ", 0.1)], num_qubits=2)},
            )

    def test_inject_learned_noise_mixed_sites_and_dressings(self):
        # Each box is handled according to its own annotations: here the noise goes before the
        # 2q gate of a left-dressed box and after the 2q gate of a right-dressed box.
        circuit = QuantumCircuit(2)
        with circuit.box([Twirl(dressing="left"), InjectNoise(ref="a", site="before")]):
            circuit.rx(0.1, 0)
            circuit.cx(0, 1)
        with circuit.box([Twirl(dressing="right"), InjectNoise(ref="b", site="after")]):
            circuit.cx(0, 1)
            circuit.rx(0.2, 1)
        noise_a = PauliLindbladMap.from_list([("XZ", 0.1)], num_qubits=2)
        noise_b = PauliLindbladMap.from_list([("ZY", 0.2)], num_qubits=2)

        expected = QuantumCircuit(2)
        expected.rx(0.1, 0)
        expected.append(_pauli_lindblad_map_to_layer_error(noise_a), [0, 1])
        expected.cx(0, 1)
        expected.cx(0, 1)
        expected.append(_pauli_lindblad_map_to_layer_error(noise_b), [0, 1])
        expected.rx(0.2, 1)

        self.assertEqual(
            _inject_learned_noise_to_boxed_circuit(circuit, {"a": noise_a, "b": noise_b}),
            expected,
        )

    def test_inject_learned_noise_box_with_permuted_qubits(self):
        # A box may bind the qubits of its body in any order. The gates must follow that binding,
        # while the noise acts on the qubits of the box in their order in the circuit.
        body = QuantumCircuit(2)
        body.rx(0.1, 0)
        body.cx(0, 1)
        circuit = QuantumCircuit(3)
        circuit.box(
            body,
            [2, 0],
            [],
            annotations=[Twirl(dressing="left"), InjectNoise(ref="r0", site="before")],
        )
        noise = PauliLindbladMap.from_list([("XZ", 0.1)], num_qubits=2)

        expected = QuantumCircuit(3)
        expected.rx(0.1, 2)
        expected.append(_pauli_lindblad_map_to_layer_error(noise), [0, 2])
        expected.cx(2, 0)

        self.assertEqual(_inject_learned_noise_to_boxed_circuit(circuit, {"r0": noise}), expected)

    def test_inject_learned_noise_boxes_without_noise(self):
        # Boxes without an InjectNoise annotation are unboxed as they are, following the binding of
        # their qubits and clbits. Measurements are only removed from a box that ends the circuit.
        noise = PauliLindbladMap.from_list([("XZ", 0.1)], num_qubits=2)
        measure_body = QuantumCircuit(2, 2)
        measure_body.rx(0.4, 0)
        measure_body.measure(0, 1)
        measure_body.measure(1, 0)

        def boxed_circuit():
            circuit = QuantumCircuit(2, 2)
            with circuit.box([Twirl(dressing="left"), InjectNoise(ref="r0", site="before")]):
                circuit.cx(0, 1)
            with circuit.box([Twirl(dressing="left")]):
                circuit.rx(0.3, 0)
            circuit.box(measure_body, [1, 0], [0, 1], annotations=[Twirl(dressing="left")])
            return circuit

        def expected_circuit(with_measurements):
            expected = QuantumCircuit(2, 2)
            expected.append(_pauli_lindblad_map_to_layer_error(noise), [0, 1])
            expected.cx(0, 1)
            expected.rx(0.3, 0)
            expected.rx(0.4, 1)
            if with_measurements:
                expected.measure(1, 1)
                expected.measure(0, 0)
            return expected

        # By default, the measurements of the final box are removed.
        self.assertEqual(
            _inject_learned_noise_to_boxed_circuit(boxed_circuit(), {"r0": noise}),
            expected_circuit(with_measurements=False),
        )
        # They are kept on request ...
        self.assertEqual(
            _inject_learned_noise_to_boxed_circuit(
                boxed_circuit(), {"r0": noise}, remove_final_measurements=False
            ),
            expected_circuit(with_measurements=True),
        )
        # ... and when the box is not the last instruction of the circuit.
        circuit = boxed_circuit()
        circuit.x(0)
        expected = expected_circuit(with_measurements=True)
        expected.x(0)
        self.assertEqual(_inject_learned_noise_to_boxed_circuit(circuit, {"r0": noise}), expected)
