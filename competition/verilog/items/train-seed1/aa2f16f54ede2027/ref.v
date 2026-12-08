module engine_f2ac27 (
    input clk,
    input rst,
    input en,
    input load,
    input [9:0] din,
    output reg [9:0] q
);
  wire fb = q[0] ^ q[5] ^ q[7];
  always @(posedge clk) begin
    if (rst) q <= 10'd449;
    else if (load) q <= din;
    else if (en) q <= {fb, q[9:1]};
  end
endmodule
