"""R49 fuzz suite package (issue #58 slice 3; design note §3 source 3).

The seeded generators and the per-arm consume functions live in
``generators.py``; the committed expected dispositions (tooth 6) live
in ``expected_dispositions.json`` beside it.
"""

from . import generators  # noqa: F401
