module engine_e4da0b (
    input [4:0] data,
    input [2:0] amt,
    output [4:0] out
);
  wire [2:0] r = (amt >= 3'd5) ? amt - 3'd5 : amt;
  wire [9:0] d = {data, data} >> r;
  assign out = d[4:0];
endmodule
