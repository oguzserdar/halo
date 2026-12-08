module block_9965bc (
    input clk,
    input clr,
    input ce,
    input wr,
    input [6:0] d,
    output reg [6:0] value
);
  wire fb = value[0] ^ value[1] ^ value[4] ^ value[6];
  always @(posedge clk) begin
    if (clr) value <= 7'd121;
    else if (wr) value <= d;
    else if (ce) value <= {value[5:0], fb};
  end
endmodule
