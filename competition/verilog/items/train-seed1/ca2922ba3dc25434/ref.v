module core_3692aa (
    input [3:0] data,
    input [1:0] amt,
    output [3:0] out
);
  wire [1:0] r = amt;
  wire [11:0] d = {{8{1'b0}}, data} >> r;
  assign out = d[3:0];
endmodule
