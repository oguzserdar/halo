module core_4d9650 (
    input [15:0] a,
    output [15:0] q
);
  assign q = {{14{a[3]}}, a[3:2]};
endmodule
