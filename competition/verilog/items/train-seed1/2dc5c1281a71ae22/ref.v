module engine_fcea7d (
    input clk,
    input srst_n,
    input step,
    input set,
    input [3:0] init,
    output reg [3:0] out
);
  wire fb = out[0] ^ out[1] ^ out[3];
  always @(posedge clk) begin
    if (!srst_n) out <= 4'd4;
    else if (set) out <= init;
    else if (step) out <= {out[2:0], fb};
  end
endmodule
