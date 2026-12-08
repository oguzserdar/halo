module core_98aec1 (
    input clk,
    input clr,
    input ce,
    input wr,
    input [9:0] d,
    output reg [9:0] value
);
  wire fb = value[3] ^ value[9];
  always @(posedge clk) begin
    if (clr) value <= 10'd422;
    else if (wr) value <= d;
    else if (ce) value <= {value[8:0], fb};
  end
endmodule
