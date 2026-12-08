module engine_b0b00b (
    input clk,
    input srst,
    input step,
    input set,
    input [8:0] init,
    output reg [8:0] out
);
  wire fb = out[1] ^ out[2] ^ out[5] ^ out[8];
  always @(posedge clk) begin
    if (srst) out <= 9'd170;
    else if (set) out <= init;
    else if (step) out <= {out[7:0], fb};
  end
endmodule
