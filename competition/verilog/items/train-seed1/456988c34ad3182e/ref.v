module logic_39d85b (
    input clk,
    input srst_n,
    input step,
    output reg [6:0] out
);
  wire fb = out[5] ^ out[6];
  always @(posedge clk) begin
    if (!srst_n) out <= 7'd34;
    else if (step) out <= {out[5:0], fb};
  end
endmodule
