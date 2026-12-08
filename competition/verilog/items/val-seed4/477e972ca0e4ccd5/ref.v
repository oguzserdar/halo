module cell_9c74e2 (
    input [15:0] a,
    input [1:0] b,
    output [15:0] q
);
  assign q = {a[15:7], b[1:0], a[4:0]};
endmodule
