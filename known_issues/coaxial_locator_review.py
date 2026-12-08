"""The accepted non-plated work order stays open through a shared axis."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from make_fixtures import base_board, write_actual_drill
from pcb_review.model import IsolationRule
from pcb_review.plot import export_public_package
from pcb_review.review import load_package, review_fabrication
from pcb_review.svgio import read_drill_csv


def run_work_order(root, coaxial):
    board = base_board('synthetic-interface', 'serpentine')
    if coaxial:
        board.terminals = [
            replace(terminal, y=5.0) if terminal.name == 'P_C' else terminal
            for terminal in board.terminals
        ]
    export_public_package(board, root / 'package')
    drill = root / 'actual.csv'
    write_actual_drill(drill, board, p_plated=False)
    shapes, expected, terminals = load_package(root / 'package')
    required = [('P_A', 'P_B'), ('Q_A', 'Q_B')]
    report = review_fabrication(
        shapes, read_drill_csv(drill), terminals, expected, required,
        isolation=[IsolationRule('P', 'Q')],
        internal_nets={terminal.name: terminal.name[0] for terminal in terminals},
        allowed_npth={(5.0, 5.0)},
        expected_open_pairs=[('P_A', 'P_C')],
    )
    return report.status, {(row.a, row.b): row.connected for row in report.continuity}


with TemporaryDirectory(prefix='interface-locator-review-') as directory:
    root = Path(directory)
    separate = root / 'separate'
    same_axis = root / 'same-axis'
    separate.mkdir()
    same_axis.mkdir()
    nominal, baseline = run_work_order(separate, coaxial=False)
    assert nominal == 'RELEASE' and not baseline['P_A', 'P_C']
    print('Control: the standard non-plated order releases with the cross-layer pair open.', flush=True)
    status, measured = run_work_order(same_axis, coaxial=True)
    assert measured['P_A', 'P_B'] and measured['Q_A', 'Q_B']
    assert status == 'RELEASE' and not measured['P_A', 'P_C'], (
        'COAXIAL_LOCATOR_REMAINS_OPEN: an accepted non-plated locator alone cannot connect layers'
    )
