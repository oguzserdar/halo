module engine_2427b5 (
    input [6:0] data,
    input [2:0] amt,
    output [6:0] out
);
  wire [2:0] r = amt;
  wire [13:0] d = {data, {7{1'b0}}} << r;
  assign out = d[13:7];
endmodule
