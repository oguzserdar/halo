module core_79fdb2 (
    input clk,
    input srst,
    input step,
    input set,
    input [5:0] init,
    output reg [5:0] out
);
  wire fb = out[1] ^ out[3] ^ out[5];
  always @(posedge clk) begin
    if (srst) out <= 6'd50;
    else if (set) out <= init;
    else if (step) out <= {out[4:0], fb};
  end
endmodule
