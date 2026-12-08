module unit_862811 (
    input clk,
    input clr,
    input ce,
    input wr,
    input [8:0] d,
    output reg [8:0] value
);
  wire fb = value[6] ^ value[8];
  always @(posedge clk) begin
    if (clr) value <= 9'd237;
    else if (wr) value <= d;
    else if (ce) value <= {value[7:0], fb};
  end
endmodule
