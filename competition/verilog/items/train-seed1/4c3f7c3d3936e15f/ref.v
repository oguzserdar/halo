module cell_bb73d0 (
    input clk,
    input srst,
    input step,
    input set,
    input [9:0] init,
    output reg [9:0] out
);
  wire fb = out[0] ^ out[2] ^ out[8];
  always @(posedge clk) begin
    if (srst) out <= 10'd735;
    else if (set) out <= init;
    else if (step) out <= {fb, out[9:1]};
  end
endmodule
