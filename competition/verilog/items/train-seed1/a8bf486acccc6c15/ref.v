module block_953335 (
    input clk,
    input srst,
    input step,
    input set,
    input [8:0] init,
    output reg [8:0] out
);
  wire fb = out[0] ^ out[1];
  always @(posedge clk) begin
    if (srst) out <= 9'd176;
    else if (set) out <= init;
    else if (step) out <= {fb, out[8:1]};
  end
endmodule
