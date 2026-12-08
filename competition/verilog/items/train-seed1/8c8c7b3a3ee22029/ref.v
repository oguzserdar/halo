module engine_4e46b2 (
    input clk,
    input srst_n,
    input step,
    input set,
    input [4:0] init,
    output reg [4:0] out
);
  wire fb = out[1] ^ out[4];
  always @(posedge clk) begin
    if (!srst_n) out <= 5'd5;
    else if (set) out <= init;
    else if (step) out <= {out[3:0], fb};
  end
endmodule
