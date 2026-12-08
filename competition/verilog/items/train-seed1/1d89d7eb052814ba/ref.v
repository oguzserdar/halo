module cell_58d0fb (
    input clk,
    input srst_n,
    input step,
    input set,
    input [4:0] init,
    output reg [4:0] out
);
  wire fb = out[0] ^ out[1];
  always @(posedge clk) begin
    if (!srst_n) out <= 5'd16;
    else if (set) out <= init;
    else if (step) out <= {fb, out[4:1]};
  end
endmodule
