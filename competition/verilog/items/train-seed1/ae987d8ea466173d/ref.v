module block_453e58 (
    input clk,
    input srst_n,
    input step,
    input set,
    input [6:0] init,
    output reg [6:0] out
);
  wire fb = out[0] ^ out[1];
  always @(posedge clk) begin
    if (!srst_n) out <= 7'd75;
    else if (set) out <= init;
    else if (step) out <= {fb, out[6:1]};
  end
endmodule
