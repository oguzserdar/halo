module logic_a24371 (
    input clk,
    input srst_n,
    input step,
    output reg [5:0] out
);
  wire fb = out[0] ^ out[1] ^ out[5];
  always @(posedge clk) begin
    if (!srst_n) out <= 6'd56;
    else if (step) out <= {fb, out[5:1]};
  end
endmodule
