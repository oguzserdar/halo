module block_2e28d5 (
    input clk,
    input srst_n,
    input step,
    input set,
    input [7:0] init,
    output reg [7:0] out
);
  wire fb = out[0] ^ out[6];
  always @(posedge clk) begin
    if (!srst_n) out <= 8'd209;
    else if (set) out <= init;
    else if (step) out <= {fb, out[7:1]};
  end
endmodule
