#!/usr/bin/env python3
"""decl_repair.py: the declaration fix for an output declared twice or assigned procedurally as a net, limited to
the ports the diagnostic names and to the module's own scope, and the line-by-line check that a repair changed
declarations only."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import decl_repair  # noqa: E402
from decl_repair import (declaration_only_change, diagnostic_names, module_scope_reg_lines, other_errors,  # noqa: E402
                         repair, repair_target)

BODY = "  always @* begin\n    y = a;\n  end\nendmodule\n"


def design(ports: str, body_decl: str = "", body: str = BODY) -> str:
    return f"module m({ports});\n{body_decl}{body}"


class Repair(unittest.TestCase):
    def test_grouped_port_with_unpacked_dimensions_is_left_alone(self):
        before = "module m(input clk, output y [0:1], z);\nreg y [0:1];\nendmodule\n"
        self.assertIsNone(decl_repair.repair(before, {"y"}, set(), "m"))
        self.assertIsNone(decl_repair._gained_reg("  output y [0:1], z", "  output reg y [0:1], z"))

    def test_a_nested_unpacked_dimension_still_counts_as_grouped(self):
        # Astra round 2: [0:P[0]] stopped the old one-level bracket skip, so z was made reg with y.
        for dims in ("[0:P[0]]", "[0:P[Q[1]]]", "[0:1] [0:P[0]]", "[0:P[0]"):
            before = f"module m(input clk, output y {dims}, z);\nreg y {dims};\nendmodule\n"
            with self.subTest(dims=dims):
                self.assertIsNone(decl_repair.repair(before, {"y"}, set(), "m"))
                self.assertIsNone(decl_repair._gained_reg(f"  output y {dims}, z", f"  output reg y {dims}, z"))
        self.assertFalse(decl_repair.grouped("y [0:P[0]], output z", 1))
        # Astra round 4: an attribute (or any token but a direction) after the comma may start a further name.
        before = "module m(input clk, output y, (* keep *) z);\nreg y;\nendmodule\n"
        self.assertIsNone(decl_repair.repair(before, {"y"}, set(), "m"))
        self.assertTrue(decl_repair.grouped("y, `NAME", 1))
        # Astra round 5: a macro right after the name can expand to ", z"; a $ continues an identifier.
        macro = "`define MORE , eq\nmodule m(input clk, output lt `MORE);\nreg lt;\nendmodule\n"
        self.assertIsNone(decl_repair.repair(macro, {"lt"}, set(), "m"))
        dollar = "module m(input clk, output n$shadow, output n);\nreg n;\nendmodule\n"
        fixed = decl_repair.repair(dollar, {"n"}, set(), "m")
        self.assertIn("output n$shadow", fixed)
        self.assertIn("output reg n)", fixed)
        # Astra round 6: a reg right under a module-level if (or else, or for) is a generate block's, not the module's.
        for opener in ("if (1)", "else", "for (i = 0; i < 1; i = i + 1)"):
            scoped = (f"module m(input a, output lt);\n  {opener}\n  reg lt;\n  always @* lt = a;\nendmodule\n")
            self.assertIsNone(decl_repair.repair(scoped, {"lt"}, {"lt"}, "m"), opener)
        # Astra round 7: an escaped name such as \\end reads as a scope keyword to a plain scanner.
        escaped = "module m(input a, output lt);\n  wire \\end ;\n  reg lt;\n  always @* lt = a;\nendmodule\n"
        self.assertIsNone(decl_repair.repair(escaped, {"lt"}, {"lt"}, "m"))

    def test_a_redeclared_output_without_range(self):
        self.assertEqual(repair(design("input a, output y", "  reg y;\n"), {"y"}), design("input a, output reg y"))

    def test_a_redeclared_output_with_range(self):
        self.assertEqual(repair(design("input [3:0] a, output [3:0] y", "  reg [3:0] y;\n"), {"y"}),
                         design("input [3:0] a, output reg [3:0] y"))

    def test_a_redeclared_signed_output(self):
        self.assertEqual(repair(design("input signed [7:0] a, output signed [7:0] y", "  reg signed [7:0] y;\n"),
                                {"y"}),
                         design("input signed [7:0] a, output reg signed [7:0] y"))

    def test_a_wire_output_redeclared_becomes_reg(self):
        self.assertEqual(repair(design("input a, output wire [1:0] y", "  reg [1:0] y;\n"), {"y"}),
                         design("input a, output reg [1:0] y"))

    def test_a_wire_output_assigned_in_always_with_the_reported_name(self):
        self.assertEqual(repair(design("input [3:0] a, output [3:0] y"), set(), {"y"}),
                         design("input [3:0] a, output reg [3:0] y"))
        self.assertIsNone(repair(design("input [3:0] a, output [3:0] y"), set()))  # nothing reported

    def test_an_output_already_reg_is_untouched(self):
        self.assertIsNone(repair(design("input a, output reg y", "  reg y;\n"), {"y"}))
        self.assertIsNone(repair(design("input a, output reg [3:0] y"), set(), {"y"}))

    def test_only_the_outputs_the_diagnostic_names_are_fixed(self):
        # y is redeclared too, but the diagnostic names only z: y is left as it is.
        before = design("input a, output y, output z", "  reg y;\n  reg z;\n  reg t;\n")
        self.assertEqual(repair(before, {"z"}), design("input a, output y, output reg z", "  reg y;\n  reg t;\n"))
        self.assertIsNone(repair(design("input [3:0] a, output y", "  reg [3:0] a;\n"), {"a"}, {"a"}))  # an input

    def test_a_reg_inside_a_generate_block_or_function_is_not_the_port(self):
        gen = "  generate if (1) begin : g\n    reg y;\n  end endgenerate\n"
        self.assertIsNone(repair(design("input a, output y", gen), {"y"}))
        self.assertEqual(module_scope_reg_lines(design("input a, output y", gen)), {})
        func = "  function f;\n    input i;\n    reg y;\n    f = i;\n  endfunction\n"
        self.assertIsNone(repair(design("input a, output y", func), {"y"}))
        # The module-scope declaration is deleted, the generate block's own reg of the same name stays.
        both = design("input a, output y", "  reg y;\n" + gen)
        self.assertEqual(repair(both, {"y"}), design("input a, output reg y", gen))

    def test_a_reg_in_another_module_or_a_comment_is_not_the_port(self):
        later = design("input a, output y") + "module other(input b);\n  reg y;\nendmodule\n"
        self.assertIsNone(repair(later, {"y"}))
        self.assertIsNone(repair(design("input a, output y", "  /*\n  reg y;\n  */\n"), {"y"}))

    def test_the_named_module_header_is_the_one_fixed(self):
        two = "module helper(input a, output y);\n  reg y;\n" + BODY + design("input a, output y", "  reg y;\n")
        self.assertEqual(repair(two, {"y"}, module="m"),
                         "module helper(input a, output y);\n  reg y;\n" + BODY + design("input a, output reg y"))

    def test_a_struct_member_or_other_unmodelled_scope_is_never_deleted(self):
        struct = "  typedef struct packed {\n    reg y;\n    reg [3:0] w;\n  } pair_t;\n"
        self.assertIsNone(repair(design("input a, output y", struct), {"y"}, {"y"}))
        self.assertIsNone(module_scope_reg_lines(design("input a, output y", struct)))
        braces = "  wire [1:0] p = {\n    a,\n    a};\n  reg y;\n"  # a brace closed before the reg line
        self.assertEqual(repair(design("input a, output y", braces), {"y"}),
                         design("input a, output reg y", braces.replace("  reg y;\n", "")))

    def test_grouped_output_ports_are_not_repaired(self):
        # output y, z: making y reg would make z reg too, which the diagnostic did not name.
        self.assertIsNone(repair(design("input a, output y, z", "  reg y;\n"), {"y"}))
        self.assertIsNone(repair(design("input a, output [3:0] y, z"), set(), {"y"}))
        self.assertEqual(repair(design("input a, output y, output z", "  reg y;\n"), {"y"}),
                         design("input a, output reg y, output z"))  # a new direction is not a group

    def test_a_name_holding_reg_is_left_alone_as_documented(self):
        self.assertIsNone(repair(design("input a, output [3:0] q_reg", "  reg [3:0] q_reg;\n"), {"q_reg"}))

    def test_no_fix_or_no_header_is_none(self):
        self.assertIsNone(repair(design("input a, output y", "  wire w;\n"), {"y"}))
        self.assertIsNone(repair("assign y = a;\n", set(), {"y"}))


class Diagnostics(unittest.TestCase):
    def test_the_error_kind_and_names_come_from_the_diagnostic(self):
        red = "dut.v:2: error: 'n' has already been declared in this scope."
        lv = ("dut.v:4: error: 'n' is not a valid l-value for a procedural assignment.\n"
              "dut.v:5: error: 'k' is not a valid l-value for a procedural assignment.")
        self.assertEqual((repair_target(red), diagnostic_names(red)), ("redeclared", ({"n"}, set())))
        self.assertEqual((repair_target(lv), diagnostic_names(lv)), ("l_value", (set(), {"n", "k"})))
        self.assertIsNone(repair_target("dut.v:3: syntax error"))

    def test_errors_of_another_kind_are_listed(self):
        self.assertEqual(other_errors("dut.v:2: error: 'n' has already been declared in this scope.\n"
                                      "dut.v:1:      : It was declared here as a net.\n"
                                      "dut.v:4: error: 'k' is not a valid l-value for a procedural assignment.\n"
                                      "dut.v:5: error: 'y['sd0]' is not a valid l-value for a procedural assignment.\n"
                                      "3 error(s) during elaboration."), [])
        self.assertEqual(other_errors("dut.v:2: error: 'n' has already been declared in this scope.\n"
                                      "dut.v:7: syntax error\nI give up."), ["dut.v:7: syntax error"])


class DeclarationOnly(unittest.TestCase):
    def test_a_repair_changes_declarations_only(self):
        before = design("input a,\n  output [3:0] y,\n  output z", "  reg [3:0] y;\n  reg z;\n")
        self.assertEqual(declaration_only_change(before, repair(before, {"y", "z"}), {"y", "z"}), (None, ["y", "z"]))
        before = design("input a, output y")
        self.assertEqual(declaration_only_change(before, repair(before, set(), {"y"}), {"y"}), (None, ["y"]))

    def test_any_other_change_is_refused(self):
        before = design("input a, output y, output z", "  reg y;\n")
        fixed = repair(before, {"y"})
        gen = design("input a, output y, output z", "  generate if (1) begin : g\n    reg y;\n  end endgenerate\n")
        for after, allowed, against in (
                (fixed.replace("y = a", "y = ~a"), {"y"}, before),                    # logic changed
                (fixed.replace("endmodule", "  wire w;\nendmodule"), {"y"}, before),  # a line added
                (fixed.replace("output reg y", "output reg y, output q"), {"y"}, before),  # a port added
                (before.replace("  reg y;\n", ""), {"y"}, before),                    # reg deleted, port not reg
                (before, {"y"}, before),                                              # nothing changed
                (fixed, {"z"}, before),                                               # y not named
                (gen.replace("output y", "output reg y").replace("    reg y;\n", ""), {"y"}, gen),  # wrong scope
                (design("input a, output reg y, z"), {"y"}, design("input a, output y, z", "  reg y;\n"))):  # group
            with self.subTest(after=after, allowed=allowed):
                problem, names = declaration_only_change(against, after, allowed)
                self.assertIsNotNone(problem)
                self.assertEqual(names, [])


if __name__ == "__main__":
    unittest.main()
