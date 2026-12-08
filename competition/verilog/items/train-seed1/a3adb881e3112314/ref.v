module path_713917 (
    input clk,
    input srst_n,
    input step,
    input set,
    input [6:0] init,
    output reg [6:0] out
);
  wire fb = out[4] ^ out[6];
  always @(posedge clk) begin
    if (!srst_n) out <= 7'd10;
    else if (set) out <= init;
    else if (step) out <= {out[5:0], fb};
  end
endmodule
