module path_99d819 (
    input clk,
    input clr,
    input ce,
    input wr,
    input [6:0] d,
    output reg [6:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 7'd13;
    else if (wr) value <= d;
    else if (ce) value <= {value[0], value[6:1]} ^ ({7{value[0]}} & 7'b0101000);
  end
endmodule
