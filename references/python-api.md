# Python engineering API

```python
from pathlib import Path
from kicad_engineering.schematic import Schematic
from kicad_engineering.pcb import PCB
from kicad_engineering.validation import netlist, check, compare_netlist
from kicad_engineering.recovery import checkpoint

root = Path('/project')
checkpoint(root)  # affected editors must be closed
s = Schematic(root / 'demo.kicad_sch')
print(s.inspect(), s.pins('R1'))
s.property('R1', 'Value', '2k2')
s.save()
b = PCB(root / 'demo.kicad_pcb')
print(b.inspect())
b.move('R1', at=[65,55], angle=90)
b.save()
report = check('drc', b.path, root / 'artifacts' / 'drc-next.txt')
assert report['passed'], report
```

`Schematic`: place, find, pins, property, transform, duplicate, wire, marker,
add_sheet, rename_sheet, bus_entry, graphic, page, delete, inspect, save.
`PCB`: add_footprint, footprint, move, net, track, via, outline, zone, fill, text
(supports `angle`, `bold`, `thickness`), label_footprint_pins, polygon,
logo_from_image, configure, remove, inspect (includes `footprint` FPID and
per-pad `number`/`net`/`at`), save, apply. `PCB.board` and `PCB.p` expose the
real installed native objects for advanced operations; inspect `dir`, `help`,
and method signatures first. Keep `save()` guards for offline writes.

`routing.route_between` requires matching assigned pad nets. `synchronize_new_board`
imports an actual KiCad XML netlist into an empty board using explicit placements.
Existing-board synchronization is a verified GUI operation (Update PCB from
Schematic), not an undocumented SWIG method.

Use source-specific rules for advanced grouping/alignment/dimensions, stackup,
differential pairs, tuning, or logos. The generic native object access is an
extension mechanism, not evidence that every such operation is preimplemented.

For custom execution, place the script inside the project and use `run-script`.
Scripts should raise on failed verification, use new artifact paths, and avoid
non-idempotent retries. `runtime.run` supplies process-group timeouts. The API
functions themselves do not constitute a complete OS sandbox; use the host's
permissions or the bubblewrap entry point.

Inspected local signatures include `SaveBoard(path, board, aSkipSettings=False)`,
`WriteDRCReport(board,path,EDA_UNITS,bool)`, `ExportSpecctraDSN(board,path)`, and
`CONNECTIVITY_DATA.GetUnconnectedCount(aVisibileOnly)`. `ImportSpecctraSES(path)`
uses the editor's active board and must run in that editor's process.
